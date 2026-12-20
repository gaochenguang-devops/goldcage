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
