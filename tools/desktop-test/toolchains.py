"""Offline checks with miniature, disposable toolchains."""
import io
import hashlib
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from unittest.mock import patch

sys.path.insert(0, "/usr/local/share/studio")
import studio_toolchains as tc


def archive(dest, version):
    with tarfile.open(dest, "w:xz") as out:
        for name in tc.COMMANDS:
            payload = f"#!/bin/sh\necho v{version}\n".encode()
            entry = tarfile.TarInfo(f"{tc.package(version)}/bin/{name}")
            entry.mode = 0o755
            entry.size = len(payload)
            out.addfile(entry, io.BytesIO(payload))
    return hashlib.sha256(dest.read_bytes()).hexdigest()


def rejected(action, message):
    try:
        action()
    except tc.ToolError as exc:
        assert str(exc) == message, exc
    else:
        raise AssertionError(message)


with tempfile.TemporaryDirectory() as tmp:
    home = Path(tmp)
    manager = tc.Manager(home)
    first, second = list(tc.VERSIONS)[:2]
    def fetch(version, dest):
        archive(dest, version)

    with patch.object(tc, "download", fetch):
        rejected(lambda: manager.activate(first), "Checksum mismatch")
        assert manager.current() is None
        with patch("shutil.disk_usage") as usage:
            usage.return_value.free = 0
            rejected(lambda: manager.activate(first), "Not enough disk space")
        for version in (first, second):
            tc.VERSIONS[version][tc.ARCH] = archive(home / "test.tar.xz", version)
        manager.bin.mkdir(parents=True, exist_ok=True)
        existing = manager.bin / "npm"
        existing.write_text("personal")
        rejected(lambda: manager.activate(first), "Existing command conflict")
        assert existing.read_text() == "personal" and manager.current() is None
        existing.unlink()
        manager.activate(first)
        assert manager.current() == first
        with patch.object(tc, "download", lambda v, p: p.write_bytes(b"broken")):
            rejected(lambda: manager.activate(second), "Checksum mismatch")
        assert manager.current() == first
        manager.activate(second)
        assert tc.Manager(home).current() == second
        with patch.object(tc, "download", side_effect=AssertionError("offline")):
            manager.rollback()
        assert manager.current() == first and manager.previous() == second
        for cmd in tc.COMMANDS:
            assert (manager.bin / cmd).resolve() == manager.versions / first / "bin" / cmd
print("PASS Node checksums, space, command conflicts, atomic switching, persistence and offline rollback")

# Use the same local test packages to exercise the GTK buttons in an isolated HOME.
import runpy
import time

assert os.environ["HOME"].startswith("/tmp/tmp.")
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="chain_test")
Gtk = ui["Gtk"]
app = Gtk.Application(application_id="org.goldcage.ToolchainTest")
app.register(None)
window = ui["Studio"](app)
window.tabs[7].clicked()


def click(control):
    assert control.get_sensitive()
    control.clicked()
    deadline = time.monotonic() + 5
    while window.chain_busy and time.monotonic() < deadline:
        Gtk.main_iteration_do(False)
        time.sleep(.003)
    assert not window.chain_busy


with patch.object(tc, "download", fetch):
    click(window.chain_buttons[first])
    assert window.chain.current() == first
    with patch("os.replace", side_effect=OSError("Simulated write failure")):
        click(window.chain_buttons[second])
    assert window.chain.current() == first and window.chain.previous() is None
    assert "Simulated" in window.chain_status.get_text()
    click(window.chain_buttons[second])
    click(window.chain_back)
    assert window.chain.current() == first
    window = window.switch_language()
    assert window.heading.get_text() == "工具链" and first in window.chain_current.get_text()
    assert window.scroll.get_hadjustment().get_upper() <= window.scroll.get_hadjustment().get_page_size()
with patch("subprocess.Popen") as start:
    window.setup_system("Java JDK")
    assert start.call_args.args[0][-2:] == ["Java JDK", "zh"]
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "bin").mkdir()
    (root / "bin/java").symlink_to("/bin/true")
    assert tc.system_status("Java JDK", root)[1] == ["javac"]
    assert tc.system_status("Python 3", root)[1] == ["python3", "pip3", "venv"]
with patch("builtins.input", return_value="n"), patch("subprocess.run") as run:
    tc.install_system("Go (Golang)", False)
    run.assert_not_called()
print("PASS Debian tool detection, terminal arguments and cancelled installation")
import studio_sdk as sdk
import subprocess

def fake_sdk(url, dest):
    lang, v = next((name, v) for name, versions in sdk.CATALOG.items()
                   for v, assets in versions.items() if assets[tc.ARCH][0] == url)
    with tarfile.open(dest, "w:gz") as tar:
        for cmd in sdk.COMMANDS[lang]:
            payload = f"#!/bin/sh\necho {v}\n".encode()
            entry = tarfile.TarInfo("runtime/bin/" + cmd)
            entry.size, entry.mode = len(payload), 0o755
            tar.addfile(entry, io.BytesIO(payload))
    sdk.CATALOG[lang][v][tc.ARCH][1] = hashlib.sha256(dest.read_bytes()).hexdigest()

packages = {}
with tempfile.TemporaryDirectory() as tmp:
    for versions in sdk.CATALOG.values():
        for assets in versions.values():
            url = assets[tc.ARCH][0]
            path = Path(tmp) / "fixture"
            fake_sdk(url, path)
            packages[url] = path.read_bytes()
with patch.object(sdk, "fetch", lambda url, dest: dest.write_bytes(packages[url])):
    for lang, versions in sdk.CATALOG.items():
        _, choice, action = window.sdk_rows[lang]
        a, b = list(versions)[:2]
        click(action)
        assert window.sdk.active(lang) == a, window.sdk_status.get_text()
        with patch.object(sdk, "fetch", lambda url, path: path.write_bytes(b"bad")):
            rejected(lambda: window.sdk.activate(lang, b), "Checksum mismatch")
        assert window.sdk.active(lang) == a, window.sdk_status.get_text()
        choice.set_active_id(b)
        click(action)
        assert sdk.SDK().active(lang) == b
        with patch.object(sdk, "fetch", side_effect=AssertionError("offline")):
            choice.set_active_id(a)
            click(action)
        assert window.sdk.active(lang) == a, window.sdk_status.get_text()
print("PASS SDK selection, checksums, offline switching and persistence")
literal = "$(echo expanded) $HOME ' spaced"
window.sdk.save({"GOPROXY": literal, "GOPATH": "/tmp/go folder"})
rejected(lambda: window.sdk.save({"GOPATH": "~/go"}), "Use absolute paths for GOPATH")
assert sdk.SDK().values()["GOPROXY"] == literal
result = subprocess.check_output(["bash", "-ec", """
. /usr/local/bin/box-sdk-env
test "$GOROOT/bin/go" = "$(command -v go)"
test "$JAVA_HOME/bin/java" = "$(command -v java)"
test "$GOPATH" = "/tmp/go folder"
python3 --version
echo "$GOPROXY"
"""], text=True)
assert result.splitlines() == [window.sdk.active("Python"), literal]
for lang in sdk.CATALOG:
    window.sdk.activate(lang, None)
    assert not window.sdk.active(lang)
print("PASS SDK shell exports, literal values, validation and default PATH")
window.destroy()
print("PASS toolchain UI, failed commit, retry, rollback and language switch")
