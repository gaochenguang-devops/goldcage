import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/usr/local/share/studio")
import studio_ssh as ssh

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    key = root / "key with spaces"
    key.touch()
    profile = dict(host="2001:db8::1", user="dev", port="2222", mode="key",
                   key=str(key), jump="ops@bastion:2200")
    for sftp in (True, False):
        cmd = ssh.command(profile, sftp)
        assert cmd[-1] == ("[2001:db8::1]" if sftp else "2001:db8::1")
        assert str(key) in cmd and "ops@bastion:2200" in cmd
    for k, bad in [("host","-oProxyCommand=bad"), ("user","user;bad"), ("port","65536"),
                   ("jump","-F/tmp/config"), ("jump","a@host:0"), ("key","/not/a/key")]:
        try:
            ssh.command(dict(profile, **{k:bad}))
        except ValueError:
            continue
        raise AssertionError(k)
    config = root / "config"
    config.write_text("Host prod staging # note\nHost * !secret *.dev\nHost prod\n")
    assert ssh.aliases(config) == ["prod", "staging"]
    saved = root / "connections.json"
    ssh.save(saved, {"Demo":profile})
    assert ssh.load(saved) == {"Demo":profile} and saved.stat().st_mode & 0o077 == 0
    for mode in ssh.MODES:
        cmd = ssh.command(dict(profile,host="example.test",mode=mode,jump=""))
        subprocess.run([cmd[0], "-G", *cmd[1:]], check=True, stdout=subprocess.DEVNULL)
print("PASS SSH profiles, aliases, authentication options, IPv6, jump host and invalid arguments")

import socket
import threading
import studio_remote as remote

with tempfile.TemporaryDirectory() as temp:
    path = Path(temp) / "groups.json"
    grouped = dict(profile, group="开发", mode="auto", key="", jump="", host="127.0.0.1")
    ssh.save(path, {"old": profile, "new": grouped})
    assert ssh.load(path) == {"old": profile, "new": grouped}
    for kind in "LRD":
        args = remote.forwarding(grouped, kind, "8080", "::1", "80")
        rule = args[args.index("-" + kind) + 1]
        assert rule == "127.0.0.1:8080" + ("" if kind == "D" else ":[::1]:80")
        subprocess.run([args[0], "-G", *args[1:]], check=True, stdout=subprocess.DEVNULL)
    for rule in [("D", "0"), ("X", "80"), ("L", "80", "-bad", "22"), ("R", "80", "local", "65536")]:
        try:
            remote.forwarding(grouped, *rule)
        except ValueError:
            continue
        raise AssertionError(rule)
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        def banner():
            with server.accept()[0] as peer:
                peer.sendall(b"SSH-2.0-test\r\n")
        threading.Thread(target=banner, daemon=True).start()
        assert remote.probe(dict(grouped, port=str(server.getsockname()[1]))).endswith(" ms")
print("PASS SSH groups, banner check and forwarding rules")

# Exercise the actual client over the same socket adapter without requiring sshd.
import paramiko
import struct

parent, peer = socket.socketpair()
with remote.SFTPSocket(fileno=parent.detach()) as channel, peer:
    channel.settimeout(2)
    peer.sendall(struct.pack(">IBI", 5, 2, 3))  # SSH_FXP_VERSION
    client = paramiko.SFTPClient(channel)
    assert peer.recv(9) == struct.pack(">IBI", 5, 1, 3)  # SSH_FXP_INIT
    client.close()
print("PASS OpenSSH socket adapter and SFTP handshake")

import runpy
assert os.environ["HOME"].startswith("/tmp/tmp.")
ui = runpy.run_path("desktop/root/usr/local/bin/box-studio", run_name="test")
Gtk, GLib = ui["Gtk"], ui["GLib"]
app = Gtk.Application(application_id="org.gc.TestSSH")
app.register(None)
ui["prefs"].save_language("zh")
w = ui["Studio"](app)
w.page(8)
page = w.stack.get_child_by_name("8").get_children()
cards = page[-1]
new = page[0].get_children()[-1]
level = page[2].get_children()[-1]
level.set_value(37)
assert w.glass.get_value() == 37
import studio_ssh as store

def act(button, values=(), confirm=True):
    def respond():
        dialog = next(t for t in Gtk.Window.list_toplevels() if isinstance(t, Gtk.Dialog) and t.get_visible())
        try:
            if values:
                form = dialog.get_content_area().get_children()[0].get_child().get_child()
                server, login = [child for child in form if isinstance(child, Gtk.Grid)]
                for (grid, x, y), value in zip(((server, 0, 0), (server, 1, 0),
                                               (server, 0, 1), (login, 0, 0)), values):
                    grid.get_child_at(x, y).get_children()[1].get_children()[0].set_text(value)
        finally:
            dialog.response(Gtk.ResponseType.OK if confirm else Gtk.ResponseType.CANCEL)
    GLib.timeout_add(100, respond)
    button.clicked()
    assert w.studio_content.get_opacity() == 1

def actions():
    card = cards.get_children()[0]
    assert card.get_orientation() == Gtk.Orientation.HORIZONTAL
    icon, info, bar = card.get_children()
    assert info.get_orientation() == Gtk.Orientation.VERTICAL
    assert bar.get_valign() == Gtk.Align.CENTER
    assert bar.get_orientation() == Gtk.Orientation.HORIZONTAL
    assert len(bar.get_children()) == 7
    return bar.get_children()

act(new, ("Demo", "Development", "dev.example.com", "deploy"))
assert "Demo" in store.load(store.PROFILE)
act(actions()[-2], ("API",))
assert list(store.load(store.PROFILE)) == ["API"]
act(actions()[-1], confirm=False)
assert "API" in store.load(store.PROFILE)
act(actions()[-1])
assert not store.load(store.PROFILE)
act(new, ("API Server", "Development", "dev.example.com", "deploy"))
act(new, ("Database", "Staging", "db.example.com", "admin"))
act(new, ("Web Server", "Production", "web.example.com", "ops"))
groups = page[1].get_children()[0]
assert groups.set_active_id("g:Staging") and len(cards.get_children()) == 1
assert page[0].get_children()[1].get_text() == "1 / 3"
groups.set_active(0)
assert len(cards.get_children()) == 3
print("PASS SSH connection list, dialogs, rename, cancel, confirm deletion and groups")
import studio_remote
from unittest.mock import patch
with patch.object(studio_remote, "launch") as launch, patch.object(studio_remote, "files") as files:
    actions()[0].clicked()
    assert launch.call_args.args[0][-1] == "dev.example.com"
    actions()[1].clicked()
    assert files.call_args.args[1]["host"] == "dev.example.com"
    actions()[2].clicked()
    assert launch.call_args.args[0][0] == "/usr/bin/sftp"
w.destroy()

import studio_remote as remote
import time

def until(predicate):
    deadline = time.monotonic() + 4
    while not predicate():
        while Gtk.events_pending():
            Gtk.main_iteration()
        assert time.monotonic() < deadline
        time.sleep(.02)

marker = Path.home() / "session-pid"
first = remote.launch(["/bin/sh", "-c", 'test -t 0 && echo $$ > "$HOME/session-pid"; exec sleep 30'])
until(marker.exists)
pid = int(marker.read_text())
second = remote.launch(["/bin/true"])
window = first.get_toplevel()
assert window == second.get_toplevel() and window.book.get_n_pages() == 2
until(lambda: not second.running)
assert second.retry.get_sensitive()
second.retry.clicked()
assert second.running
until(lambda: not second.running)
third = remote.launch(["/bin/true"], False)
assert third.get_toplevel() != window
until(lambda: not third.running)
third.get_toplevel().destroy()
with patch("studio_terminal.confirm", return_value=False):
    window.close_tab(None, first)
    assert first.running
with patch("studio_terminal.confirm", return_value=True):
    window.close_tab(None, first)
until(lambda: not Path(f"/proc/{pid}").exists())
window.close_tab(None, second)
print("PASS Studio VTE pseudo-terminal, tab reuse, new window, reconnect and disconnect")

import studio_session_tools as tools
shell = remote.launch(["/bin/sh"])
window = shell.get_toplevel()
tab = shell.get_parent()
other = window.split_page(shell, ["/bin/sh"])
assert len(tab.get_children()) == 2 and other.get_parent() == tab
assert not shell.split.get_visible() and other.close.get_visible()
assert not window.split_page(shell, ["/bin/sh"])
assert not tools.valid("echo one\necho two") and not tools.valid("\x1b[31m")
until(lambda: shell.ready and other.ready)
shell.insert("touch ~/left-test")
other.insert("touch ~/right-test")
assert shell.history == ["touch ~/left-test"] and other.history == ["touch ~/right-test"]
left, right = Path.home()/"left-test", Path.home()/"right-test"
time.sleep(.1)
assert not left.exists() and not right.exists()
shell.term.feed_child(b"\n")
until(left.exists)
assert not right.exists()
assert tools.toggle("pwd") == ["pwd"] and tools.favorites() == ["pwd"]
assert tools.FAVORITES.stat().st_mode & 0o077 == 0
assert tools.toggle("pwd") == []
with patch("studio_terminal.confirm", return_value=True):
    window.close_pane(shell)
    assert other.running and other.split.get_visible()
    other.term.feed_child(b"\n")
    until(right.exists)
    new = window.split_page(other, ["/bin/sh","-c","echo LOG_MARKER"], True)
    assert tab.get_orientation() == Gtk.Orientation.VERTICAL
    until(lambda: not new.running)
    log = Path.home() / "export.txt"
    tools.export(new.term, log)
    assert "LOG_MARKER" in log.read_text() and log.stat().st_mode & 0o077 == 0
    try:
        tools.export(other.term, log)
    except GLib.Error:
        pass
    else:
        raise AssertionError("Existing log overwritten")
    window.close_pane(new)
    window.close_tab(None, tab)
print("PASS SSH split isolation, close and re-split, explicit history, favorites and private log export")
