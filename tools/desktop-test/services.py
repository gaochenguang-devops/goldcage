"""Exercise the services page on a private display and network."""
import os
import runpy
import socket
import time
from unittest.mock import patch

assert os.environ["HOME"].startswith("/tmp/tmp.")
assert os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"
studio = runpy.run_path("/usr/local/bin/box-studio", run_name="test_services")
services = studio["services"]
Gtk, Gdk = studio["Gtk"], studio["Gdk"]
app = Gtk.Application(application_id="org.goldcage.TestServices")
app.register(None)
window = studio["Studio"](app)


def wait():
    deadline = time.monotonic() + 8
    while not window.refresh_button.get_sensitive():
        assert time.monotonic() < deadline
        Gtk.main_iteration_do(False)
        time.sleep(.01)
    assert "Failed" not in window.service_count.get_text()


samples = """LISTEN 0 16 *:8443 *:* users:(("node",pid=23,fd=4))
LISTEN 0 16 [::1]:8080 [::]:*
LISTEN 0 16 [fe80::1%eth0]:9000 [::]:*
LISTEN 0 16 bad:foo *:*
"""
wild, local, other = services.parse(samples, 6)
assert wild.preview_url("https") == "https://[::1]:8443"
assert local.preview_url("http") == "http://[::1]:8080"
assert other.preview_url("http") is None
assert not local.preview_url("file")
assert services.Listener("0.0.0.0", 80, "").preview_url("http") == "http://127.0.0.1:80"
assert not services.Listener("192.0.2.1", 80, "").preview_url("http")
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    sock.listen()
    port = sock.getsockname()[1]
    window.tabs[4].clicked()
    wait()
    rows = window.service_rows.get_children()
    line = next(r for r in rows if r.get_children()[0].get_text() == str(port))
    _, address, process, copy, preview = line.get_children()
    assert address.get_text() == "127.0.0.1"
    assert str(os.getpid()) in process.get_text(), process.get_text()
    copy.clicked()
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    assert clipboard.wait_for_text() == f"http://127.0.0.1:{port}"
    window.protocol.set_active(1)
    with patch.object(studio["Gio"].AppInfo, "launch_default_for_uri") as launch:
        preview.clicked()
        launch.assert_called_once_with(f"https://127.0.0.1:{port}", None)
window.refresh_button.clicked()
wait()
assert all(r.get_children()[0].get_text() != str(port) for r in window.service_rows.get_children())
with patch.object(services, "listeners", side_effect=OSError):
    window.refresh_button.clicked()
    while not window.refresh_button.get_sensitive():
        Gtk.main_iteration_do(True)
    assert "Failed" in window.service_count.get_text()
window.destroy()
print("PASS Studio TCP listeners, process, URL policy, clipboard, preview, refresh and error")
