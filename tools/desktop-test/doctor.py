"""Exercise the installed CLI without a desktop, personal data or network."""
import json
import os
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
