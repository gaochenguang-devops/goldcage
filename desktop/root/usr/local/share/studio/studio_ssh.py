"""Saved OpenSSH destinations. Authentication stays in the terminal."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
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
            not isinstance(item, dict) or set(item) != set(FIELDS)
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


def panel(window, row, label, button, fill):
    from gi.repository import Gtk
    from studio_shell import Choice

    page = row(12, True)
    profiles = {}
    choices = Choice()
    top = row()
    fill(top, label("SSH connections", "title"))
    top.add(button("Refresh", lambda: refresh()))
    top.add(button("New connection", lambda: refresh("new")))
    page.add(top)
    page.add(choices)
    entries = {}
    mode = Choice()
    for key, title in MODES.items():
        mode.append(key, tr(title))

    def field(key, title, hint):
        line = row()
        caption = label(title, "small")
        caption.set_size_request(148, -1)
        line.add(caption)
        control = mode if key == "mode" else Gtk.Entry(placeholder_text=tr(hint))
        entries[key] = control
        fill(line, control)
        page.add(line)
        return line

    field("name", "Connection name", "Optional for quick connections")
    field("host", "Host or alias", "server.example.com")
    field("user", "Username", "Use SSH config if empty")
    field("port", "Port", "22")
    field("mode", "Authentication", "")
    key_line = field("key", "Private key", "~/.ssh/id_ed25519")
    field("jump", "Jump host", "user@bastion:22")
    info = label("Passwords and passphrases are requested in the terminal.", "muted")
    info.set_line_wrap(True)
    page.add(info)
    actions = row()
    page.add(actions)
    message = label("", "gold")
    message.set_line_wrap(True)
    page.add(message)

    def browse():
        d = Gtk.FileChooserDialog(title=tr("Private key"), transient_for=window,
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

    def selected(_):
        ident = choices.get_active_id()
        saved = ident.startswith("p:")
        item = profiles[ident[2:]] if saved else {}
        for key, control in entries.items():
            if key != "mode":
                control.set_text(item.get(key, ""))
        if saved:
            entries["name"].set_text(ident[2:])
        if ident.startswith("a:"):
            entries["host"].set_text(ident[2:])
        mode.set_active_id(item.get("mode", "auto"))
        remove.set_sensitive(saved)
        message.set_text("")

    def refresh(target=None):
        nonlocal profiles
        try:
            profiles = load(PROFILE)
            names = aliases(CONFIG)
        except (OSError, ValueError) as exc:
            message.set_text(str(exc))
            return
        choices.remove_all()
        choices.append("new", tr("Quick connection"))
        for name in sorted(profiles):
            choices.append("p:" + name, name + "  ·  " + profiles[name]["host"])
        for name in names:
            choices.append("a:" + name, "~/.ssh/config  ·  " + name)
        if not choices.set_active_id(target or "new"):
            choices.set_active(0)

    def store(delete=False):
        try:
            data = load(PROFILE)
            name = entries["name"].get_text().strip()
            ident = choices.get_active_id() or ""
            if delete:
                name = ident[2:]
                d = Gtk.MessageDialog(transient_for=window, modal=True, text=tr("Delete saved connection?"),
                                      secondary_text=name)
                d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Delete"), Gtk.ResponseType.OK)
                ok = d.run() == Gtk.ResponseType.OK
                d.destroy()
                if not ok:
                    return
                data.pop(name, None)
            else:
                if not name or (name in data and ident != "p:" + name):
                    raise ValueError(tr("Enter a unique connection name."))
                item = values()
                command(item)
                data[name] = item
            save(PROFILE, data)
            refresh(None if delete else "p:" + name)
            message.set_text(tr("Done"))
        except (OSError, ValueError, RuntimeError) as exc:
            message.set_text(str(exc))

    def connect(sftp):
        try:
            args = command(values(), sftp)
            subprocess.Popen(["xfce4-terminal", "--disable-server", "--hold", "-x", *args], cwd=Path.home())
            message.set_text(tr("Terminal opened"))
        except (OSError, ValueError, RuntimeError) as exc:
            message.set_text(str(exc))

    key_line.add(button("Choose file", browse))
    mode.connect("changed", lambda _: key_line.set_sensitive(mode.get_active_id() == "key"))
    choices.connect("changed", selected)
    actions.add(button("Connect SSH", lambda: connect(False), "primary"))
    actions.add(button("SFTP", lambda: connect(True)))
    actions.add(button("Save", store))
    remove = button("Delete", lambda: store(True))
    actions.add(remove)
    remove.set_sensitive(False)
    mode.set_active(0)
    refresh()
    return page
