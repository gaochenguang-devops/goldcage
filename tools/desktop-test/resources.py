"""Offline resource regressions, run with isolate.sh."""
from types import SimpleNamespace
import os
import sys
import runpy
import time
from unittest.mock import patch

assert os.environ["HOME"].startswith("/tmp/tmp.")
sys.path.insert(0, "/usr/local/share/studio")
from studio_resources import Resources

sample = Resources()
data = {"cpu.max": "200000 100000", "cpu.stat": "usage_usec 0",
        "memory.max": "1024", "memory.current": "512"}
with patch.object(sample, "read", side_effect=data.__getitem__), \
     patch("os.sched_getaffinity", return_value=set(range(4))), \
     patch("time.monotonic", side_effect=[1, 2, 3, 4]):
    assert sample.cpu()[1] is None
    data["cpu.stat"] = "usage_usec 1000000"
    assert sample.cpu()[1] == .5
    data["cpu.max"] = "50000 100000"
    assert sample.cpu()[1] is None
    data["cpu.stat"] = "usage_usec 1250000"
    assert sample.cpu()[1] == .5
    assert sample.memory()[1] == .5
    data["memory.max"] = "max"
    assert sample.memory()[1] is None
    del data["memory.current"]
    assert sample.measure(sample.memory) == ("Unavailable", None)
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="resources_test")
Gtk = ui["Gtk"]
app = Gtk.Application(application_id="org.goldcage.ResourcesTest")
app.register(None)
window = ui["Studio"](app)


def tick(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        Gtk.main_iteration_do(False)
        time.sleep(.004)


tick(.3)
assert window.sampler and len(window.meters) == 3
assert len(window.tabs) == 9 and all(page[0] != "Monitor" for page in ui["shell"].PAGES)
Gdk = ui["Gdk"]
event = SimpleNamespace(state=Gdk.ModifierType.CONTROL_MASK, keyval=Gdk.KEY_9)
assert not window.key(None, event)
assert window.stack.get_visible_child_name() == "0"
event.keyval = Gdk.KEY_0
assert window.key(None, event)
assert window.heading.get_text() == "SSH" and window.sampler is None
window.page(0)
assert window.sampler
window.hide()
assert window.sampler is None
window.show()
tick(.3)
assert window.sampler
window.destroy()
print("PASS dashboard counters, sampler lifecycle, retired Ctrl+9 and SSH shortcut")
