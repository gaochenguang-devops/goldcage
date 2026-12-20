"""Offline resource regressions, run with isolate.sh."""
from pathlib import Path
import os
import sys
import runpy
import time
from unittest.mock import patch

assert os.environ["HOME"].startswith("/tmp/tmp.")
sys.path.insert(0, "/usr/local/share/studio")
import studio_monitor as monitor

sample = monitor.Resources()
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
fields = ["S"] + ["0"] * 21
fields[11], fields[12], fields[19], fields[21] = "30", "20", "123", "200"
line = "77 (example ) job) " + " ".join(fields)
assert monitor.parse_stat(line) == ((77, 123), "example ) job", 50, 200)
assert monitor.parse_stat(line.replace("123", "124"))[0] != (77, 123)
print("PASS CPU limit changes, unlimited and missing memory, process names and PID reuse")

ui = runpy.run_path("/usr/local/bin/box-studio", run_name="monitor_test")
Gtk = ui["Gtk"]
app = Gtk.Application(application_id="org.goldcage.MonitorTest")
app.register(None)
window = ui["Studio"](app)


def tick(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        Gtk.main_iteration_do(False)
        time.sleep(.004)


window.tabs[8].clicked()
tick(.4)
assert window.monitor_rows and window.sampler
assert window.scroll.get_hadjustment().get_upper() <= window.scroll.get_hadjustment().get_page_size()
window.update()
tick(.3)
assert window.monitor_charts[0][2].values
history = list(window.monitor_charts[0][2].values)
window.monitor_pause.clicked()
assert not window.sampler
window.monitor_sort.clicked()
assert window.sort_memory
window.monitor_pause.clicked()
assert window.monitor_charts[0][2].values == history
assert window.sampler
window.page(2)
assert not window.sampler
window.page(8)
window.hide()
assert not window.sampler
window.show()
tick(.3)
assert window.sampler
window = window.switch_language()
assert window.heading.get_text() == "系统监控"
window.destroy()
print("PASS monitor navigation, live process rows, history, pause, sort, hide and localization")
