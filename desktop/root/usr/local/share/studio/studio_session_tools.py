"""User-selected SSH commands and explicit snapshots of terminal scrollback."""
import json
from datetime import datetime
from gi.repository import Gio, GLib, Gtk
from studio_i18n import tr
from studio_shell import Choice
from studio_ssh import PROFILE, glass_window, save

FAVORITES = PROFILE.with_name("ssh-commands.json")


def valid(text):
    return isinstance(text, str) and bool(text.strip()) and text.isprintable()


def favorites():
    if not FAVORITES.exists():
        return []
    values = json.loads(FAVORITES.read_text())
    if not isinstance(values, list) or not all(valid(v) for v in values):
        raise ValueError(tr("Invalid command list"))
    return values


def toggle(text):
    if not valid(text):
        raise ValueError(tr("Enter one line of text"))
    values = favorites()
    if text in values:
        values.remove(text)
    else:
        values.insert(0, text)
    save(FAVORITES, values)
    return values


def dialog(page, title, action):
    d = Gtk.Dialog(title=tr(title) + " · " + page.title, transient_for=page.get_toplevel(),
                   modal=True, destroy_with_parent=True)
    glass_window(d)
    d.set_border_width(12)
    d.set_default_size(480, -1)
    d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr(action), Gtk.ResponseType.OK)
    d.get_widget_for_response(Gtk.ResponseType.OK).get_style_context().add_class("primary")
    area = d.get_content_area()
    area.set_spacing(9)
    area.set_border_width(6)
    return d, area


def commands(page):
    d, area = dialog(page, "Commands", "Insert without Enter")
    saved, recent = Choice(), Choice()
    entry = Gtk.Entry(placeholder_text=tr("Enter one line of text"))
    note = Gtk.Label(xalign=0, wrap=True)
    star = Gtk.Button()
    clear = Gtk.Button(label=tr("Clear history"))
    for choice, button, title in ((saved, star, "Favorite commands"), (recent, clear, "Pane history")):
        area.add(Gtk.Label(label=tr(title), xalign=0))
        line = Gtk.Box(spacing=8)
        line.pack_start(choice, True, True, 0)
        line.add(button)
        area.add(line)
        choice.connect("changed", lambda widget: entry.set_text(widget.get_active_text() or ""))
    area.add(entry)
    area.add(note)
    values = []

    def update(*_):
        value = entry.get_text()
        star.set_label(tr("Remove favorite" if value in values else "Add favorite"))
        star.set_sensitive(valid(value))
        d.set_response_sensitive(Gtk.ResponseType.OK, valid(value) and page.ready)

    def refresh(*_):
        for choice, items in ((saved, values), (recent, page.history)):
            choice.remove_all()
            for index, text in enumerate(items):
                choice.append(str(index), text)
            choice.set_sensitive(bool(items))
            if items:
                choice.caption.set_text(tr("Select"))
        clear.set_sensitive(bool(page.history))
        note.set_text(tr("History stays in this pane. Favorites are saved as plain text. Never enter secrets."))
        update()

    def favorite(*_):
        try:
            values[:] = toggle(entry.get_text())
            refresh()
        except (ValueError, OSError) as exc:
            note.set_text(str(exc))

    def forget(*_):
        page.history.clear()
        entry.set_text("")
        refresh()

    star.connect("clicked", favorite)
    clear.connect("clicked", forget)
    entry.connect("changed", update)
    refresh()
    try:
        values[:] = favorites()
        refresh()
    except (ValueError, OSError) as exc:
        note.set_text(str(exc))
    d.show_all()
    entry.grab_focus()
    if d.run() == Gtk.ResponseType.OK:
        page.insert(entry.get_text())
    d.destroy()
    page.term.grab_focus()


def export(term, path):
    from gi.repository import Vte
    stream = Gio.File.new_for_path(str(path)).create(Gio.FileCreateFlags.PRIVATE, None)
    try:
        term.write_contents_sync(stream, Vte.WriteFlags.DEFAULT, None)
    finally:
        stream.close(None)


def save_log(page):
    d = Gtk.FileChooserDialog(title=tr("Export session log") + " · " + page.title,
                              transient_for=page.get_toplevel(), action=Gtk.FileChooserAction.SAVE)
    d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Save"), Gtk.ResponseType.OK)
    d.set_current_name(datetime.now().strftime("session-%Y%m%d-%H%M%S.txt"))
    note = Gtk.Label(label=tr("Scrollback may contain secrets. Choose a new file."), wrap=True)
    note.show()
    d.set_extra_widget(note)
    while d.run() == Gtk.ResponseType.OK:
        try:
            export(page.term, d.get_filename())
            break
        except GLib.Error as exc:
            note.set_text(exc.message)
    d.destroy()
