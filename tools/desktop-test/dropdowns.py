"""Real X11 mouse presses, including delayed release on a remote desktop."""
import os
import runpy
import subprocess
import time
from pathlib import Path

assert os.environ["HOME"].startswith("/tmp/tmp.")
assert os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="dropdown_test")
Gtk = ui["Gtk"]
app = Gtk.Application(application_id="org.goldcage.DropdownTest")
app.register(None)
window = ui["Studio"](app)


def tick(seconds=.3):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        Gtk.main_iteration_do(False)
        time.sleep(.003)


def click(widget, parent, delay):
    x, y = widget.translate_coordinates(parent, widget.get_allocated_width() // 2,
                                         widget.get_allocated_height() // 2)
    _, left, top = parent.get_window().get_origin()
    scale = widget.get_scale_factor()
    subprocess.run(["xdotool", "mousemove", str((left+x)*scale), str((top+y)*scale),
                    "mousedown", "1"], check=True)
    tick(delay)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    tick(.45)


window.page(2)
window.remember(str(Path.home()))
tick(.6)
window.populate_trees([(str(Path.home()), "main"), ("/tmp", "feature/demo")])
for control in (window.tree_paths, window.paths, window.protocol):
    if control == window.protocol:
        window.page(4)
        tick(.5)
    assert len(control.options) >= 2
    original = control.get_active_id()
    click(control, window, .65)
    assert control.popup.get_mapped() and control.get_active_id() == original
    subprocess.run(["xdotool", "key", "Escape"], check=True)
    tick()
    assert window.get_mapped() and not control.popup.get_mapped()
    assert control.get_active_id() == original
    click(control, window, .07)
    assert control.popup.get_mapped()
    option = control.rows.get_row_at_index(1)
    click(option, control.popup, .06)
    assert not control.popup.get_mapped() and control.active == 1, control.get_active_text()
    print("PASS delayed release, Escape, click selection", control.get_active_text())
window.destroy()
