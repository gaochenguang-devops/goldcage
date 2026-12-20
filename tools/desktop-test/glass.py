"""Check the X11 composite output, not just the alpha value in the stylesheet."""
import os
import runpy
import time

assert os.environ["HOME"].startswith("/tmp/tmp.")
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="test_glass")
Gtk, Gdk, prefs = ui["Gtk"], ui["Gdk"], ui["prefs"]
app = Gtk.Application(application_id="org.goldcage.GlassTest")
app.register(None)
prefs.apply("setup")
prefs.apply("dusk")
back = Gtk.Window()
back.set_decorated(False)
back.set_default_size(1400, 880)
back.move(0, 0)
css = Gtk.CssProvider()
css.load_from_data(b"window {background: #ff0000;}")
back.get_style_context().add_provider(css, 900)
back.show_all()
window = ui["Studio"](app)


def tick():
    until = time.monotonic() + .45
    while time.monotonic() < until:
        Gtk.main_iteration_do(False)
        time.sleep(.003)


tick()
assert window.is_composited() and window.get_visual().get_depth() == 32
assert prefs.read(("xfwm4", "/general/scroll_workspaces", "bool")) == "false"
reds = []
for value in (0, 50, 100):
    window.glass.set_value(value)
    tick()
    x, y = window.get_position()
    pix = Gdk.pixbuf_get_from_window(window.get_screen().get_root_window(), x+420, y+680, 1, 1)
    reds.append(pix.get_pixels()[0])
assert reds[0] < 40 and reds[0] < reds[1] < reds[2] and reds[2] > 180, reds
print("PASS composited backdrop at 0/50/100 and workspace scroll disabled", reds)
window.toggle_theme()
tick()
assert window.light
greens = []
for value in (0, 50, 100):
    window.glass.set_value(value)
    tick()
    x, y = window.get_position()
    pix = Gdk.pixbuf_get_from_window(window.get_screen().get_root_window(), x+420, y+680, 1, 1)
    greens.append(pix.get_pixels()[1])
assert greens[0] > 235 and 70 < greens[1] < 125 and greens[2] < 55, greens
print("PASS daylight compositing at 0/50/100", greens)
window.toggle_theme()
tick()
window.page(2)
selected = window.paths.get_active_id()
window = window.switch_language()
tick()
assert window.heading.get_text() == "项目" and window.paths.get_active_id() == selected
assert window.glass.get_value() == 100 and prefs.language() == "zh"
window.page(5)
assert "当前版本" in window.stack.get_visible_child().get_children()[2].get_children()[0].get_text()
window.destroy()
window = ui["Studio"](app)
assert window.heading.get_text() == "工作台"
window = window.switch_language()
assert window.heading.get_text() == "Dashboard" and prefs.language() == "en"
window.destroy()
back.destroy()
print("PASS Studio language switching, localized release notes and persistence")
