"""Saved OpenSSH destinations. OpenSSH handles authentication."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import threading
import tempfile
from studio_i18n import tr

MODES = {"auto": "OpenSSH defaults", "password": "Password", "key": "Private key", "agent": "SSH Agent"}
FIELDS = ("host", "user", "port", "mode", "key", "jump")
PROFILE = Path.home() / ".local/state/goldcage-studio/ssh.json"
CONFIG = Path.home() / ".ssh/config"


def load(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or any(
            not isinstance(item, dict) or set(item) - {"group"} != set(FIELDS)
            or not all(isinstance(v, str) for v in item.values()) or item["mode"] not in MODES
            for item in data.values()):
        raise ValueError(tr("Invalid SSH profiles"))
    return data


def save(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        pending = Path(temp) / "profiles"
        pending.touch(mode=0o600)
        pending.write_text(json.dumps(data, ensure_ascii=False, indent=2))
        pending.replace(path)


def hostname(value):
    if ":" in value:
        try:
            return "%" not in value and bool(ipaddress.IPv6Address(value))
        except ValueError:
            return False
    return bool(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9._-]*", value))


def aliases(path):
    result = {}
    if path.is_file():
        for line in path.read_text(errors="replace").splitlines():
            if re.match(r"^\s*Host[\s=]", line, re.I):
                for name in shlex.split(line.replace("=", " ", 1), comments=True)[1:]:
                    if hostname(name):
                        result[name] = None
    return list(result)


def port_ok(port):
    return bool(re.fullmatch(r"[0-9]{1,5}", port)) and 0 < int(port) <= 65535


def command(item, sftp=False):
    host, user, port, mode, key, jump = (item[k] for k in FIELDS)
    if not hostname(host) or (port and not port_ok(port)):
        raise ValueError(tr("Check host and port (1–65535)."))
    args = ["/usr/bin/sftp" if sftp else "/usr/bin/ssh", "-o", "ConnectTimeout=15"]
    if user:
        if not re.fullmatch(r"[\w.][\w.-]*", user):
            raise ValueError(tr("Invalid SSH user"))
        args += ["-o", "User=" + user]
    if port:
        args += ["-o", "Port=" + port]
    if jump:
        parts = re.fullmatch(r"(?:[\w.][\w.-]*@)?(\[[0-9a-fA-F:]+\]|[\w.][\w.-]*)(?::([0-9]+))?", jump)
        if not parts or not hostname(parts[1].strip("[]")) or (parts[2] and not port_ok(parts[2])):
            raise ValueError(tr("Invalid jump host"))
        args += ["-J", jump]
    if mode == "password":
        args += ["-o", "PreferredAuthentications=keyboard-interactive,password", "-o", "PubkeyAuthentication=no"]
    elif mode == "key":
        identity = Path(key).expanduser()
        if not identity.is_absolute() or not identity.is_file() or not os.access(identity, os.R_OK):
            raise ValueError(tr("Choose a readable private key."))
        args += ["-i", str(identity), "-o", "IdentitiesOnly=yes", "-o", "PreferredAuthentications=publickey"]
    elif mode == "agent":
        args += ["-o", "IdentityFile=none", "-o", "IdentitiesOnly=no", "-o", "PreferredAuthentications=publickey"]
    elif mode != "auto":
        raise ValueError(tr("Invalid SSH profiles"))
    return [*args, "--", f"[{host}]" if sftp and ":" in host else host]


def glass_window(widget):
    widget.set_name("studio")
    # Keep underlying labels from showing through a translucent modal form.
    parent = widget.get_transient_for()
    content = getattr(parent, "studio_content", None)
    if widget.get_modal() and content is not None:
        previous = content.get_opacity()
        widget.connect("show", lambda *_: content.set_opacity(.12))
        widget.connect("destroy", lambda *_: content.set_opacity(previous))
    visual = widget.get_screen().get_rgba_visual()
    if visual:
        widget.set_visual(visual)
    widget.get_style_context().add_class("ssh-window")


def panel(window, row, label, button, fill):
    from gi.repository import Gtk, GLib
    import studio_remote as remote
    from studio_shell import Choice

    from gi.repository import Pango

    page = row(12, True)
    profiles = {}
    top = row()
    top.add(label("SSH connections", "title"))
    count = label("", "gold")
    fill(top, count)
    top.add(button("Refresh", lambda: refresh()))
    top.add(button("New connection", lambda: editor(), "primary"))
    page.add(top)
    filters = row()
    groups = Choice()
    groups.set_size_request(164, -1)
    filters.add(groups)
    search = Gtk.SearchEntry(placeholder_text=tr("Search connections"))
    fill(filters, search)
    page.add(filters)
    tabs = Gtk.CheckButton(label=tr("Open in a new GoldCage SSH tab"))
    tabs.set_active(True)
    options = row(10)
    fill(options, tabs)
    options.add(label("Glass transparency", "small"))
    level = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=window.glass.get_adjustment())
    level.set_draw_value(False)
    level.set_size_request(120, -1)
    level.get_accessible().set_name(tr("Glass transparency"))
    options.add(level)
    page.add(options)
    message = label("", "gold")
    message.set_line_wrap(True)
    page.add(message)
    message.set_no_show_all(True)
    message.connect("notify::label", lambda widget, _: widget.set_visible(bool(widget.get_text())))
    cards = row(9, True)
    page.add(cards)

    def editor(original=None):
        d_editor = Gtk.Dialog(title=tr("Edit connection" if original else "New connection"),
                              transient_for=window, modal=True)
        glass_window(d_editor)
        d_editor.set_default_size(min(660, window.get_size()[0] - 36), -1)
        d_editor.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL,
                             tr("Quick connection"), Gtk.ResponseType.APPLY,
                             tr("Save"), Gtk.ResponseType.OK)
        d_editor.get_widget_for_response(Gtk.ResponseType.OK).get_style_context().add_class("primary")
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(min(468, max(260, window.get_size()[1] - 145)))
        scroll.set_min_content_width(min(640, window.get_size()[0] - 60))
        fill(d_editor.get_content_area(), scroll)
        form = row(12, True)
        d_editor.set_border_width(10)
        form.set_border_width(8)
        scroll.add(form)
        entries = {}
        mode = Choice()
        for key, title in MODES.items():
            mode.append(key, tr(title))

        def section(title):
            form.add(label(title, "gold"))
            grid = Gtk.Grid(column_spacing=15, row_spacing=10, column_homogeneous=True)
            form.add(grid)
            return grid

        def field(grid, key, title, hint, col, index, width=1):
            box = row(3, True)
            box.add(label(title, "small"))
            line = row()
            box.add(line)
            control = mode if key == "mode" else Gtk.Entry(placeholder_text=tr(hint))
            control.get_accessible().set_name(tr(title))
            entries[key] = control
            fill(line, control)
            grid.attach(box, col, index, width, 1)
            return line

        server = section("Server details")
        field(server, "name", "Connection name", "Optional for quick connections", 0, 0)
        field(server, "group", "Group", "Optional group", 1, 0)
        field(server, "host", "Host or alias", "server.example.com", 0, 1)
        field(server, "port", "Port", "22", 1, 1)
        login = section("Sign-in settings")
        field(login, "user", "Username", "Use SSH config if empty", 0, 0)
        field(login, "mode", "Authentication", "", 1, 0)
        key_line = field(login, "key", "Private key", "~/.ssh/id_ed25519", 0, 1, 2)
        field(login, "jump", "Jump host", "user@bastion:22", 0, 2, 2)

        warning = label("", "gold")
        warning.set_line_wrap(True)
        d_editor.get_content_area().add(warning)

        def browse():
            d = Gtk.FileChooserDialog(title=tr("Private key"), transient_for=d_editor,
                                      action=Gtk.FileChooserAction.OPEN)
            d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Open"), Gtk.ResponseType.OK)
            d.set_show_hidden(True)
            d.set_current_folder(str(CONFIG.parent if CONFIG.parent.is_dir() else Path.home()))
            if d.run() == Gtk.ResponseType.OK:
                entries["key"].set_text(d.get_filename())
            d.destroy()

        def values():
            item = {key: control.get_text().strip() for key, control in entries.items() if key not in ("mode", "name")}
            item["mode"] = mode.get_active_id()
            if item["mode"] != "key":
                item["key"] = ""
            return item

        key_line.add(button("Choose file", browse))
        key_field = key_line.get_parent()
        key_field.show_all()
        key_field.set_no_show_all(True)
        mode.connect("changed", lambda _: key_field.set_visible(mode.get_active_id() == "key"))
        initial = profiles[original] if original else {}
        group = groups.get_active_id() or ""
        for key, control in entries.items():
            if key != "mode":
                control.set_text(initial.get(key, ""))
        entries["name"].set_text(original or "")
        if not original and group.startswith("g:"):
            entries["group"].set_text(group[2:])
        mode.set_active_id(initial.get("mode", "auto"))
        try:
            names = aliases(CONFIG)
            if names:
                model = Gtk.ListStore(str)
                for alias in names:
                    model.append([alias])
                completion = Gtk.EntryCompletion()
                completion.set_model(model)
                completion.set_text_column(0)
                entries["host"].set_completion(completion)
        except (OSError, ValueError) as exc:
            warning.set_text(str(exc))
        note = label("OpenSSH prompts for credentials. Passwords are never saved.", "muted")
        note.set_line_wrap(True)
        form.add(note)
        d_editor.show_all()
        while True:
            response = d_editor.run()
            if response not in (Gtk.ResponseType.OK, Gtk.ResponseType.APPLY):
                break
            try:
                item = values()
                args = command(item)
                if response == Gtk.ResponseType.APPLY:
                    remote.launch(args, tabs.get_active())
                    message.set_text(tr("Terminal opened"))
                    break
                name = entries["name"].get_text().strip()
                data = load(PROFILE)
                if not name or (name in data and name != original):
                    raise ValueError(tr("Enter a unique connection name."))
                if original:
                    if data.get(original) != initial:
                        raise ValueError(tr("Connection changed. Refresh and try again."))
                    del data[original]
                data[name] = item
                save(PROFILE, data)
                search.set_text("")
                refresh(item["group"])
                break
            except (OSError, ValueError, RuntimeError) as exc:
                warning.set_text(str(exc))
        d_editor.destroy()

    def delete(name, item):
        dialog = Gtk.MessageDialog(transient_for=window, modal=True, text=tr("Delete saved connection?"),
                                   secondary_text=name + " · " + item["host"])
        glass_window(dialog)
        dialog.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Delete"), Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        confirmed = dialog.run() == Gtk.ResponseType.OK
        dialog.destroy()
        if confirmed:
            try:
                data = load(PROFILE)
                if data.get(name) != item:
                    raise ValueError(tr("Connection changed. Refresh and try again."))
                del data[name]
                save(PROFILE, data)
                refresh()
            except (ValueError, OSError) as exc:
                message.set_text(str(exc))

    def connect(item, files=False, cli=False):
        try:
            args = command(item, cli)
            if files:
                remote.files(window, item, row, button, fill, label)
            else:
                remote.launch(args, tabs.get_active())
                message.set_text(tr("Terminal opened"))
        except (ValueError, RuntimeError, OSError) as exc:
            message.set_text(str(exc))

    def check(item, test, status):
        test.set_sensitive(False)
        status.set_text(tr("Checking…"))

        def finish(result):
            if test.get_parent():
                test.set_sensitive(True)
                status.set_text(result)
                status.set_tooltip_text(result)

        def worker():
            try:
                result = remote.probe(item)
            except Exception as exc:
                result = tr("Check failed") + " · " + str(exc)
            GLib.idle_add(finish, result)
        threading.Thread(target=worker, daemon=True).start()

    def tunnel(item):
        d = Gtk.Dialog(title=tr("Port forwarding"), transient_for=window, modal=True)
        glass_window(d)
        d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Start"), Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_spacing(8)
        area.set_border_width(14)
        kinds = Choice()
        for key, title in (("L", "Local → Remote"), ("R", "Remote → Local"), ("D", "Dynamic SOCKS")):
            kinds.append(key, tr(title))
        area.add(kinds)
        listen, dest, port = [Gtk.Entry(placeholder_text=tr(t)) for t in
                              ("Listening port", "Destination host", "Destination port")]
        dest.set_text("127.0.0.1")
        for control in (listen, dest, port):
            area.add(control)
        area.add(label("127.0.0.1 · " + tr("Close the terminal tab to stop forwarding."), "small"))
        warning = label("", "gold")
        area.add(warning)
        def changed(_):
            for control in (dest, port):
                control.set_sensitive(kinds.get_active_id() != "D")
        kinds.connect("changed", changed)
        kinds.set_active(0)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            try:
                args = remote.forwarding(item, kinds.get_active_id(), listen.get_text().strip(),
                                         dest.get_text().strip(), port.get_text().strip())
                remote.launch(args, tabs.get_active())
                message.set_text(tr("Terminal opened"))
                break
            except (ValueError, RuntimeError, OSError) as exc:
                warning.set_text(str(exc))
        d.destroy()

    def card(name, item):
        line = row(10)
        line.get_style_context().add_class("meters")
        icon = Gtk.Image.new_from_icon_name("network-server-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        icon.get_style_context().add_class("ssh-server")
        icon.set_valign(Gtk.Align.CENTER)
        line.add(icon)
        info = row(3, True)
        fill(line, info)
        address = (item["user"] + "@" if item["user"] else "") + item["host"]
        if item["port"]:
            address += " · " + item["port"]
        for value, style in [(name, "title"), (address, "small"),
                             ((item.get("group") or tr("Ungrouped")) + " · " + tr(MODES[item["mode"]]), "muted")]:
            text = label("", style)
            text.set_text(value)
            text.set_tooltip_text(value)
            text.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            text.set_width_chars(10)
            info.add(text)
        status = text
        actions = row(5)
        actions.get_style_context().add_class("ssh-actions")
        actions.set_valign(Gtk.Align.CENTER)
        line.pack_end(actions, False, False, 0)
        actions.add(button("SSH", lambda: connect(item), "primary"))
        actions.add(button("SFTP", lambda: connect(item, files=True)))
        actions.add(button("SFTP terminal", lambda: connect(item, cli=True)))
        test = button("Check", lambda: check(item, test, status))
        actions.add(test)
        actions.add(button("Port forwarding", lambda: tunnel(item)))
        actions.add(button("Edit", lambda: editor(name)))
        actions.add(button("Delete", lambda: delete(name, item), "ssh-delete"))
        cards.add(line)

    def render(*_):
        for child in cards.get_children():
            child.destroy()
        group = groups.get_active_id()
        query = search.get_text().strip().casefold()
        for name, item in sorted(profiles.items(), key=lambda pair: pair[0].casefold()):
            value = item.get("group", "")
            if group not in ("*", "g:" + value if value else "-"):
                continue
            if query in " ".join((name, value, item["host"], item["user"])).casefold():
                card(name, item)
        count.set_text(f"{len(cards.get_children())} / {len(profiles)}")
        if not cards.get_children():
            empty = row(12, True)
            empty.get_style_context().add_class("meters")
            empty.set_border_width(16)
            empty.add(label("No matching connections" if profiles else "No saved connections", "title", .5))
            if not profiles:
                empty.add(label("Add a server to open SSH and SFTP from this list.", "muted", .5))
                add = button("New connection", lambda: editor(), "primary")
                add.set_halign(Gtk.Align.CENTER)
                empty.add(add)
            cards.add(empty)
        cards.show_all()

    def refresh(saved_group=None):
        nonlocal profiles
        try:
            profiles = load(PROFILE)
        except (ValueError, OSError) as exc:
            message.set_text(str(exc))
            return
        message.set_text("")
        current = groups.get_active_id() or "*"
        if saved_group is not None and current != "*":
            current = "g:" + saved_group if saved_group else "-"
        groups.remove_all()
        groups.append("*", tr("All groups"))
        groups.append("-", tr("Ungrouped"))
        for group in sorted({item["group"] for item in profiles.values() if item.get("group")}):
            groups.append("g:" + group, group)
        if not groups.set_active_id(current):
            groups.set_active(0)

    groups.connect("changed", render)
    search.connect("search-changed", render)
    refresh()
    return page
