"""Studio-owned terminal windows for interactive OpenSSH processes."""
from pathlib import Path

import gi
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte
from studio_i18n import tr


def confirm(window, title):
    dialog = Gtk.MessageDialog(transient_for=window, modal=True, text=tr(title))
    dialog.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Disconnect"), Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    result = dialog.run()
    dialog.destroy()
    return result == Gtk.ResponseType.OK


class Session(Gtk.Box):
    def __init__(self, args):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.args = args
        self.running = False
        self.connect("destroy", self.stop)
        self.bar = Gtk.Box(spacing=6, margin=6)
        self.add(self.bar)
        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.bar.pack_start(self.status, True, True, 0)
        for name, callback in (("Copy", self.copy), ("Paste", self.paste), ("Reconnect", self.start)):
            button = Gtk.Button(label=tr(name))
            button.connect("clicked", callback)
            self.bar.add(button)
        self.retry = button
        self.content = Gtk.Box()
        self.pack_start(self.content, True, True, 0)
        self.term = term = Vte.Terminal()
        term.set_scrollback_lines(10000)
        term.set_font(Pango.FontDescription("Monospace 11"))
        term.set_color_background(Gdk.RGBA(.04, .065, .11, 1))
        term.set_color_foreground(Gdk.RGBA(.91, .94, .98, 1))
        term.connect("key-press-event", self.key)
        term.connect("child-exited", self.exited)
        self.content.pack_start(term, True, True, 0)
        self.content.add(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL,
                                       adjustment=term.get_vadjustment()))
        self.content.show_all()
        self.start()

    def copy(self, *_):
        self.term.copy_clipboard_format(Vte.Format.TEXT)

    def paste(self, *_):
        self.term.paste_clipboard()

    def key(self, _, event):
        mods = Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK
        if event.state & mods == mods:
            key = Gdk.keyval_to_lower(event.keyval)
            if key in (Gdk.KEY_c, Gdk.KEY_v):
                (self.copy if key == Gdk.KEY_c else self.paste)()
                return True
        return False

    def start(self, *_):
        if self.running:
            return
        term = self.term
        term.reset(True, True)
        self.retry.set_sensitive(False)
        self.running = True
        self.status.set_text(tr("Starting session…"))
        self.cancel = Gio.Cancellable()
        term.spawn_async(Vte.PtyFlags.DEFAULT, str(Path.home()), self.args, None,
                         GLib.SpawnFlags.DEFAULT, None, None, -1, self.cancel, self.started, None)
        term.grab_focus()

    def started(self, term, pid, error, *_):
        if term != self.term or not self.running:
            return
        if error:
            self.exited(term, 0)
            self.status.set_text(str(error))
        else:
            self.status.set_text(tr("Session running") + "   ·   Ctrl+Shift+C / V")

    def exited(self, term, status):
        if term == self.term and self.running:
            self.running = False
            self.retry.set_sensitive(True)
            self.status.set_text(tr("Session ended"))

    def stop(self, *_):
        self.running = False
        self.cancel.cancel()


class SSHWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="GoldCage SSH")
        self.set_name("studio")
        screen = self.get_screen()
        self.set_default_size(min(980, screen.get_width() - 60), min(630, screen.get_height() - 90))
        self.book = Gtk.Notebook(scrollable=True)
        self.add(self.book)
        self.connect("delete-event", self.guard)
        self.book.connect("switch-page", lambda _, page, index: GLib.idle_add(self.focus_page))

    def focus_page(self):
        page = self.book.get_nth_page(self.book.get_current_page())
        if page:
            page.term.grab_focus()

    def guard(self, *_):
        return any(page.running for page in self.book.get_children()) and not confirm(
            self, "Disconnect all sessions in this window?")

    def close_tab(self, _, page):
        if page.running and not confirm(self, "Disconnect this session?"):
            return
        page.destroy()
        if not self.book.get_n_pages():
            self.destroy()

    def open_session(self, args):
        page = Session(args)
        kind = "SFTP" if args[0].endswith("/sftp") else "SSH"
        if "-N" in args:
            kind = tr("Port forwarding")
        header = Gtk.Box(spacing=6)
        title = kind + " · " + args[-1]
        header.add(Gtk.Label(label=title, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=30))
        header.set_tooltip_text(title)
        close = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        close.connect("clicked", self.close_tab, page)
        header.add(close)
        header.show_all()
        page.show_all()
        index = self.book.append_page(page, header)
        self.book.set_tab_reorderable(page, True)
        self.book.set_current_page(index)
        self.show_all()
        self.present()
        page.term.grab_focus()
        return page
