"""Exercise the installed CLI without a desktop, personal data or network."""
import json
import os
import runpy
from pathlib import Path
import subprocess
import tempfile


def run(home, expected, **env):
    result = subprocess.run(
        ["/usr/local/bin/gc", "doctor", "--json"], text=True, capture_output=True,
        env=dict(os.environ, HOME=str(home), **env), timeout=10,
    )
    assert result.returncode == expected, result
    assert str(home) not in result.stdout and not result.stderr, result
    report = json.loads(result.stdout)
    checks = {c["id"]: c["status"] for c in report["checks"]}
    assert report["errors"] == list(checks.values()).count("error")
    assert report["warnings"] == list(checks.values()).count("warn")
    return checks


with tempfile.TemporaryDirectory() as directory:
    home = Path(directory)
    checks = run(home, 0)
    assert checks["session"] == "warn" and checks["workspace"] == "ok"
    assert checks["claude"] == "info" and checks["git"] == "ok"
    assert not list(home.iterdir())
    assert run(home / "absent", 1)["home"] == "error"
    home.chmod(0o500)
    try:
        assert run(home, 1)["home"] == "error"
    finally:
        home.chmod(0o700)
    missing = run(home, 1, PATH="/nonexistent")
    assert all(missing[key] == "error" for key in ("code", "codex", "git"))
    print("PASS doctor JSON, offline session, missing tools, missing and read-only home")


network_status = runpy.run_path("/usr/local/bin/gc")["network_status"]


def interface(name, local, prefix):
    return {"ifname": name, "addr_info": [
        {"family": "inet", "local": local, "prefixlen": prefix}]}


tun = interface("tun0", "172.19.0.1", 30)
assert network_status([tun])[0] == "warn"
assert network_status([tun, interface("eth0", "172.19.0.2", 16)])[0] == "error"
assert network_status([tun, interface("eth0", "172.28.164.2", 24)])[0] == "ok"
print("PASS IPv4 subnet collision, isolated subnet and missing interface")
