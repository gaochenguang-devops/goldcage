"""GTK navigation, search and settings regression checks on a private display."""
import os
from pathlib import Path
import runpy
import time

assert os.environ["HOME"].startswith("/tmp/tmp.")
assert os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="studio_test")
Gtk, prefs = ui["Gtk"], ui["prefs"]
app = Gtk.Application(application_id="org.goldcage.NavigationTest")
app.register(None)
prefs.apply("setup")
window = ui["Studio"](app)


def tick(seconds=.2):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        Gtk.main_iteration_do(False)
        time.sleep(.005)


tick()
area = window.get_display().get_monitor(0).get_workarea()
assert window.get_size()[0] <= area.width and window.get_size()[1] <= area.height
assert window.scroll.get_hadjustment().get_upper() <= window.scroll.get_hadjustment().get_page_size()
assert window.stack.get_visible_child_name() == "0"
assert window.project_summary.get_text()
assert window.get_title() == "GoldCage Studio"
assert window.heading.get_text() == "Dashboard"
assert not hasattr(window, "net") and not hasattr(window, "traffic")
assert all(tab.get_child().get_children()[0].get_pixbuf() for tab in window.tabs)
assert not any("\u4e00" <= ch <= "\u9fff" for ch in str(window.releases))
print("PASS English Studio, offline notes, navigation icons and no bandwidth sampling")
assert window.project_summary.is_ancestor(window.stack.get_visible_child())
assert window.quick_services.is_ancestor(window.stack.get_visible_child())
trend = window.meters[0][2]
for i in range(52):
    trend.sample(i / 50)
assert len(trend.values) == 48 and trend.values[-1] == 1
assert trend.get_pixbuf().get_width() == 96
trend.sample(None)
assert not trend.values and trend.get_pixbuf() is None
first = Path.home() / "first project"
first.mkdir()
window.remember(str(first))
window.remember(str(Path.home()))
window.other_projects.get_children()[0].clicked()
assert window.paths.get_active_id() == str(first)
assert window.stack.get_visible_child_name() == "0"
listener = ui["services"].Listener
window.show_services([listener("127.0.0.1", port, "test") for port in (3000, 8000, 8000, 8001, 8002, 8003)])
links = window.quick_services.get_children()
assert len(links) == 3 and ":8000" in links[0].get_tooltip_text()
print("PASS Studio 3.5 trend history, project selection and service shortcuts")
window.notes_button.clicked()
tick()
assert window.stack.get_visible_child_name() == "5"
assert len(window.releases) >= 3
assert "Current version" in window.stack.get_visible_child().get_children()[2].get_children()[0].get_text()
assert window.scroll.get_hadjustment().get_upper() <= window.scroll.get_hadjustment().get_page_size()
window.tabs[0].clicked()
window.tabs[5].clicked()
assert window.stack.get_visible_child_name() == "5"
print("PASS offline release notes, history and both entry points")
window.search_button.clicked()
tick()
palette = window.palette
palette.query.set_text("Projects")
palette.query.emit("activate")
tick()
assert window.stack.get_visible_child_name() == "2"
window.search_button.clicked()
window.palette.query.set_text("zzzz-no-match")
window.palette.query.emit("activate")
assert window.palette.get_visible()
window.palette.destroy()
window.tabs[1].clicked()
def brightness():
    tick(.35)
    return window.get_style_context().get_color(ui["Gtk"].StateFlags.NORMAL).red


for mode in ("swift", "day"):
    window.presets[mode].clicked()
    assert prefs.state()["mode"] == mode
    assert all(prefs.read(k) == "false" for k in prefs.LIVE_WINDOWS)
assert brightness() < .4
for panel in (1, 2):
    assert prefs.read((prefs.PANEL, f"/panels/panel-{panel}/background-rgba", "double[]"))[0] > .8
assert prefs.read(("xfce4-terminal", "/color-background", "string")) == "#f8fafc"
window.destroy()
window = ui["Studio"](app)
assert brightness() < .4
window.theme_switch.clicked()
assert brightness() > .8
assert prefs.state()["mode"] == "dusk"
for panel in (1, 2):
    assert prefs.read((prefs.PANEL, f"/panels/panel-{panel}/background-rgba", "double[]"))[0] < .2
window.theme_switch.clicked()
assert brightness() < .4
window.page(1)
print("PASS day/night contrast, persisted theme, terminal and both XFCE panels")
window.actions["focus"].clicked()
assert prefs.read(prefs.ICONS) == "0"
window.actions["restore"].clicked()
assert prefs.read(("xfce4-panel", "/panels/panel-1/size", "uint")) == "26"
window.tabs[0].clicked()
tick()
window.destroy()
print("PASS Studio 3 navigation, command search, no results, themes, focus and restore")
