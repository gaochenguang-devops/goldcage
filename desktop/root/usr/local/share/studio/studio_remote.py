"""OpenSSH diagnostics and forwarding, plus a graphical SFTP browser."""
import os
from pathlib import Path
import posixpath
import socket
import stat
import subprocess
import tempfile
import threading
import time
from studio_i18n import tr
from studio_ssh import command, glass_window, hostname, port_ok


def launch(args, tab=True):
    from gi.repository import Gio
    try:
        from studio_terminal import SSHWindow
    except (ImportError, ValueError) as exc:
        raise RuntimeError(tr("Rebuild the desktop image to install VTE.")) from exc
    app = Gio.Application.get_default()
    if tab:
        for window in app.get_windows():
            if isinstance(window, SSHWindow):
                return window.open_session(args)
    return SSHWindow(app).open_session(args)


def forwarding(item, kind, listen, target="", port=""):
    if kind not in ("L", "R", "D") or not port_ok(listen):
        raise ValueError(tr("Invalid forwarding rule"))
    rule = "127.0.0.1:" + listen
    if kind != "D":
        if not hostname(target) or not port_ok(port):
            raise ValueError(tr("Invalid forwarding rule"))
        rule += ":" + ("[" + target + "]" if ":" in target else target) + ":" + port
    args = command(item)
    return args[:1] + ["-N", "-o", "ExitOnForwardFailure=yes", "-o",
                                "ServerAliveInterval=30", "-" + kind, rule] + args[1:]


def config(args):
    raw = subprocess.check_output([args[0], "-G", *args[1:]], stdin=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=5, text=True)
    return dict(line.split(" ", 1) for line in raw.splitlines() if " " in line)


def probe(item):
    options = config(command(item))
    jump = options.get("proxyjump")
    if jump and jump != "none":
        from urllib.parse import urlsplit
        first = urlsplit("//" + jump.split(",")[0])
        if not first.hostname or not hostname(first.hostname):
            raise ValueError(tr("Invalid jump host"))
        options = config(["/usr/bin/ssh", "--", first.hostname])
        if first.port:
            options["port"] = str(first.port)
        label = tr("Jump host only")
    elif "proxycommand" in options:
        raise ValueError(tr("Check ProxyCommand connections in a terminal."))
    else:
        label = tr("SSH service")
    start = time.monotonic()
    with socket.create_connection((options["hostname"], int(options["port"])), timeout=5) as sock:
        with sock.makefile("rb") as reader:
            for _ in range(12):
                line = reader.readline(256)
                if line.startswith(b"SSH-"):
                    return f"{label} · {tr('Reachable')} · {round((time.monotonic()-start)*1000)} ms"
                if not line or time.monotonic() - start > 5:
                    break
    raise ValueError(tr("No SSH banner received"))


class SFTPSocket(socket.socket):
    # Paramiko includes a channel name in its SFTP log messages.
    def get_name(self):
        return "openssh"


class Session:
    def __init__(self, item):
        import paramiko
        args = command(item)
        parent, child = socket.socketpair()
        self.sock = SFTPSocket(fileno=parent.detach())
        self.sock.settimeout(90)
        self.process = None
        try:
            with child:
                self.process = subprocess.Popen(
                    [args[0], "-T", "-s", *args[1:], "sftp"], stdin=child, stdout=child,
                    start_new_session=True, cwd=Path.home(),
                    env=dict(os.environ, SSH_ASKPASS_REQUIRE="force", SSH_ASKPASS="/usr/bin/ssh-askpass"))
            self.client = paramiko.SFTPClient(self.sock)
        except Exception:
            self.close()
            raise

    def close(self):
        self.sock.close()
        if self.process and self.process.poll() is None:
            self.process.terminate()
            threading.Thread(target=self.process.wait, daemon=True).start()

    def upload(self, source, dest):
        with open(source, "rb") as src, self.client.open(dest, "wx") as out:
            out.set_pipelined(True)
            while chunk := src.read(65536):
                out.write(chunk)

    def download(self, source, dest):
        with tempfile.TemporaryDirectory(dir=Path(dest).parent) as tmp:
            path = Path(tmp) / "file"
            self.client.get(source, str(path))
            os.replace(path, dest)


def files(window, item, row, button, fill, label):
    from gi.repository import Gtk, GLib
    dialog = Gtk.Dialog(title="SFTP · " + item["host"], transient_for=window, modal=True)
    glass_window(dialog)
    dialog.set_default_size(min(790, window.get_size()[0]), min(540, window.get_size()[1]))
    body = dialog.get_content_area()
    body.set_spacing(10)
    body.set_border_width(14)
    bar = row()
    body.add(bar)
    location = Gtk.Entry()
    model = Gtk.ListStore(str, str, str, bool, str)
    view = Gtk.TreeView(model=model)
    for i, title in enumerate(("Name", "Size", "Modified")):
        col = Gtk.TreeViewColumn(tr(title), Gtk.CellRendererText(), text=i)
        if i == 0:
            icon = Gtk.CellRendererPixbuf()
            col.pack_start(icon, False)
            col.add_attribute(icon, "icon-name", 4)
            col.reorder(icon, 0)
        col.set_expand(i == 0)
        view.append_column(col)
    scroll = Gtk.ScrolledWindow()
    scroll.add(view)
    fill(body, scroll)
    controls = row()
    body.add(controls)
    status = label("", "gold")
    status.set_line_wrap(True)
    body.add(status)
    session = None
    directory = "."
    closed = False

    def execute(work):
        body.set_sensitive(False)
        status.set_text(tr("Working…"))

        def finish(result, error):
            nonlocal directory
            if closed:
                return
            body.set_sensitive(True)
            status.set_text(error or tr("Done"))
            if result:
                directory, items = result
                model.clear()
                for attr in items:
                    folder = stat.S_ISDIR(attr.st_mode or 0)
                    model.append([attr.filename, "—" if folder else str(attr.st_size),
                                  time.strftime("%Y-%m-%d %H:%M", time.localtime(attr.st_mtime or 0)), folder,
                                  "folder" if folder else "text-x-generic"])
            location.set_text(directory)

        def worker():
            nonlocal session
            try:
                if session is None:
                    session = Session(item)
                if closed:
                    session.close()
                    return
                result = work(session)
            except Exception as exc:
                GLib.idle_add(finish, None, str(exc) or tr("SFTP connection failed"))
            else:
                GLib.idle_add(finish, result, None)
        threading.Thread(target=worker, daemon=True).start()

    def listing(s, path):
        path = s.client.normalize(path)
        return path, sorted(s.client.listdir_attr(path),
                            key=lambda a: (not stat.S_ISDIR(a.st_mode or 0), a.filename.lower()))

    def browse(path):
        execute(lambda s: listing(s, path))

    def selected():
        _, it = view.get_selection().get_selected()
        if it is None:
            status.set_text(tr("Select a file"))
            return
        name = model[it][0]
        if "/" in name or name in (".", ".."):
            return
        remote = posixpath.join(directory, name)
        if model[it][3]:
            browse(remote)
        else:
            transfer(remote)

    def transfer(remote=None):
        d = Gtk.FileChooserDialog(title=tr("Download" if remote else "Upload"), transient_for=dialog,
                                  action=Gtk.FileChooserAction.SAVE if remote else Gtk.FileChooserAction.OPEN)
        d.add_buttons(tr("Cancel"), Gtk.ResponseType.CANCEL, tr("Download" if remote else "Upload"), Gtk.ResponseType.OK)
        if remote:
            d.set_current_name(posixpath.basename(remote))
            d.set_do_overwrite_confirmation(True)
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if path and remote:
            execute(lambda s: s.download(remote, path))
        elif path:
            def upload(s):
                s.upload(path, posixpath.join(directory, Path(path).name))
                return listing(s, directory)
            execute(upload)

    bar.add(button("↑", lambda: browse(posixpath.dirname(directory))))
    fill(bar, location)
    location.connect("activate", lambda _: browse(location.get_text()))
    bar.add(button("Open", lambda: browse(location.get_text())))
    view.connect("row-activated", lambda *_: selected())
    controls.add(button("Upload", transfer))
    controls.add(button("Open / Download", selected))
    controls.add(button("Refresh", lambda: browse(directory)))
    dialog.show_all()
    browse(".")
    dialog.run()
    closed = True
    if session:
        session.close()
    dialog.destroy()
