"""Studio-owned terminal windows for interactive OpenSSH processes."""
from pathlib import Path

import gi
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, Vte
from studio_i18n import tr
from studio_ssh import glass_window, load, PROFILE, command
from studio_shell import Choice
import studio_session_tools as tools


def confirm(window, title):
    dialog = Gtk.MessageDialog(transient_for=window, modal=True, text=tr(title))
    glass_window(dialog)
    dialog.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Disconnect"), Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.CANCEL)
    result = dialog.run()
    dialog.destroy()
    return result == Gtk.ResponseType.OK


class Session(Gtk.Box):
    def __init__(self, args):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.args = args
        self.history = []
        self.shell = "-N" not in args and not args[0].endswith("/sftp")
        kind = "SSH" if self.shell else ("SFTP" if "-N" not in args else tr("Port forwarding"))
        user = next((v[5:] for v in args if v.startswith("User=")), "")
        port = next((v[5:] for v in args if v.startswith("Port=")), "")
        self.title = kind + " · " + (user + "@" if user else "") + args[-1] + (":" + port if port else "")
        self.running = False
        self.ready = False
        self.connect("destroy", self.stop)
        self.bar = Gtk.Box(spacing=6, margin=6)
        self.bar.get_style_context().add_class("ssh-tools")
        self.add(self.bar)
        self.indicator = Gtk.Label(label="●")
        self.bar.add(self.indicator)
        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        self.bar.pack_start(self.status, True, True, 0)
        def tool(icon, name, callback):
            button = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
            button.set_tooltip_text(tr(name))
            button.get_accessible().set_name(tr(name))
            button.connect("clicked", callback)
            self.bar.add(button)
            return button

        tool("edit-copy-symbolic", "Copy", self.copy)
        tool("edit-paste-symbolic", "Paste", self.paste)
        if self.shell:
            commands = Gtk.Button(label=tr("Commands"))
            commands.connect("clicked", lambda _: tools.commands(self))
            self.bar.add(commands)
        tool("document-save-symbolic", "Export session log", lambda _: tools.save_log(self))
        self.retry = tool("view-refresh-symbolic", "Reconnect", self.start)
        self.split = Gtk.Button(label=tr("Split"))
        self.split.connect("clicked", lambda _: self.get_toplevel().choose_split(self))
        self.bar.add(self.split)
        self.close = tool("window-close-symbolic", "Close pane",
                          lambda _: self.get_toplevel().close_pane(self))
        self.close.set_no_show_all(True)
        self.split.set_no_show_all(True)
        self.split.set_visible(self.shell)
        self.content = Gtk.Box(margin=10)
        self.pack_start(self.content, True, True, 0)
        self.term = term = Vte.Terminal()
        term.set_scrollback_lines(10000)
        term.set_font(Pango.FontDescription("Monospace 11"))
        # Let the RGBA window paint the background once, underneath the glyphs.
        term.set_clear_background(False)
        term.connect("key-press-event", self.key)
        term.connect("child-exited", self.exited)
        self.content.pack_start(term, True, True, 0)
        self.content.add(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL,
                                       adjustment=term.get_vadjustment()))
        self.content.show_all()
        self.start()

    def insert(self, text):
        if self.shell and self.ready and tools.valid(text):
            self.term.feed_child(text.encode())
            self.history[:] = [text] + [v for v in self.history if v != text][:29]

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
        self.indicator.get_style_context().add_class("ssh-running")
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
            self.ready = True
            self.status.set_text(self.title)
            self.status.set_tooltip_text(self.title + " · Ctrl+Shift+C / V")

    def exited(self, term, status):
        if term == self.term and self.running:
            self.running = False
            self.ready = False
            self.indicator.get_style_context().remove_class("ssh-running")
            self.retry.set_sensitive(True)
            self.status.set_text(tr("Session ended"))

    def stop(self, *_):
        self.running = False
        self.ready = False
        self.cancel.cancel()


class SSHWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="GoldCage SSH")
        glass_window(self)
        self.set_icon_from_file(str(Path(__file__).with_name("studio.png")))
        screen = self.get_screen()
        self.set_default_size(min(980, screen.get_width() - 60), min(630, screen.get_height() - 90))
        self.book = Gtk.Notebook(scrollable=True)
        self.studio_content = self.book
        self.book.set_show_border(False)
        self.add(self.book)
        self.connect("delete-event", self.guard)
        self.book.connect("switch-page", lambda _, page, index: GLib.idle_add(self.focus_page))

    def sync_ssh_theme(self):
        light = getattr(self.get_application(), "ssh_light", False)
        ink = Gdk.RGBA(.06, .12, .21, 1) if light else Gdk.RGBA(.91, .94, .98, 1)
        for page in self.panes():
            page.term.set_color_foreground(ink)
            page.term.set_color_cursor(ink)
            page.term.queue_draw()

    def panes(self):
        for tab in self.book.get_children():
            yield from tab.get_children()

    def focus_page(self):
        tab = self.book.get_nth_page(self.book.get_current_page())
        if tab and tab.get_children():
            tab.get_children()[0].term.grab_focus()

    def guard(self, *_):
        return any(page.running for page in self.panes()) and not confirm(
            self, "Disconnect all sessions in this window?")

    def close_tab(self, _, tab):
        if isinstance(tab, Session):
            tab = tab.get_parent()
        if any(p.running for p in tab.get_children()) and not confirm(self, "Disconnect all panes in this tab?"):
            return
        tab.destroy()
        if not self.book.get_n_pages():
            self.destroy()

    def close_pane(self, page):
        tab = page.get_parent()
        if page.running and not confirm(self, "Disconnect this session?"):
            return
        page.destroy()
        self.update_tab(tab)
        tab.get_children()[0].term.grab_focus()

    def update_tab(self, tab):
        panes = tab.get_children()
        split = len(panes) == 2
        title = "  |  ".join(p.title for p in panes)
        tab.caption.set_width_chars(32 if split else 22)
        tab.caption.set_text("  |  ".join(p.args[-1] for p in panes) if split else title)
        tab.caption.set_tooltip_text(title)
        for pane in panes:
            pane.split.set_visible(pane.shell and not split)
            pane.close.set_visible(split)

    def choose_split(self, page):
        d, area = tools.dialog(page, "Split", "Connect SSH")
        hosts, layout = Choice(), Choice()
        hosts.append("", tr("New session on this server"))
        warning = Gtk.Label(xalign=0, wrap=True)
        profiles = {}
        try:
            profiles = load(PROFILE)
            for name, item in sorted(profiles.items()):
                hosts.append(name, name + " · " + item["host"])
        except (OSError, ValueError) as exc:
            warning.set_text(str(exc))
        hosts.set_active(0)
        layout.append("horizontal", tr("Side by side"))
        layout.append("vertical", tr("Top and bottom"))
        layout.set_active(0)
        for control in (hosts, layout, warning):
            area.add(control)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            try:
                name = hosts.get_active_id()
                args = command(profiles[name]) if name else page.args
                self.split_page(page, args, layout.get_active_id() == "vertical")
                break
            except (OSError, ValueError) as exc:
                warning.set_text(str(exc))
        d.destroy()

    def split_page(self, page, args, vertical=False):
        tab = page.get_parent()
        if not page.shell or len(tab.get_children()) != 1:
            return
        tab.set_orientation(Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL)
        new = Session(args)
        new.show_all()
        # A remaining pane may occupy the second slot after its sibling closes.
        if tab.get_child1() is None:
            tab.pack1(new, True, False)
        else:
            tab.pack2(new, True, False)
        tab.set_position((tab.get_allocated_height() if vertical else tab.get_allocated_width()) // 2)
        self.update_tab(tab)
        self.sync_ssh_theme()
        new.term.grab_focus()
        return new

    def open_session(self, args):
        tab = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, wide_handle=True)
        page = Session(args)
        tab.pack1(page, True, False)
        header = Gtk.Box(spacing=6)
        header.add(Gtk.Image.new_from_icon_name("utilities-terminal-symbolic", Gtk.IconSize.MENU))
        tab.caption = Gtk.Label(ellipsize=Pango.EllipsizeMode.MIDDLE, width_chars=22, max_width_chars=36)
        header.add(tab.caption)
        close = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
        close.connect("clicked", self.close_tab, tab)
        header.add(close)
        header.show_all()
        tab.show_all()
        index = self.book.append_page(tab, header)
        self.update_tab(tab)
        self.sync_ssh_theme()
        self.book.set_tab_reorderable(tab, True)
        self.book.set_current_page(index)
        self.show_all()
        self.present()
        page.term.grab_focus()
        return page
