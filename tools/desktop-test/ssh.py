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
