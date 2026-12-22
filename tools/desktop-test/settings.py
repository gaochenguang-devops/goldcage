import os
import json
assert os.environ["HOME"].startswith("/tmp/tmp.") and os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"
import sys
sys.path.insert(0, "desktop/root/usr/local/share/studio")
import studio_settings as s

tab = (s.native.KEYS, "/commands/custom/<Primary>Tab", "string")
reverse = (s.native.KEYS, "/commands/custom/<Primary><Shift>ISO_Left_Tab", "string")
alt = (s.native.KEYS, "/xfwm4/custom/<Alt>Tab", "string")
alt_before = s.read(alt)
assert s.read(s.HOTKEY) is None
baseline = {k: s.read(k) for k in [s.HOTKEY, s.ICONS, *s.settings("day")]}
for a in ("setup", "setup", "day", "swift"):
    s.apply(a)
    assert s.read(s.HOTKEY) == s.STUDIO
    assert s.read(tab).endswith(" alt+Tab") and s.read(reverse).endswith(" alt+shift+Tab")
    assert s.read(alt) == alt_before
    for key, expected in s.settings("dusk" if a == "setup" else a).items():
        assert s.read(key) == expected, (key, s.read(key), expected)
    assert s.read(s.native.PANELS) == [1, 2]
    assert s.read(s.native.PLUGINS)[0] == 201
    assert all(s.read(k) == "false" for k in s.LIVE_WINDOWS)
    assert s.read(("xsettings", "/Gtk/EnableAnimations", "bool")) == "false"
    assert (s.native.PANEL_DIR / "launcher-207/gold-207.desktop").exists()
    print(a, "ok")
for profile in ("low", "high", "custom"):
    s.apply(profile)
    assert all(s.read(k) == "false" for k in s.LIVE_WINDOWS)
for version in (1, 2):
    data = s.state()
    data["native_version"] = version
    for key in s.LIVE_WINDOWS:
        data["keys"]["|".join(key)] = {"before": baseline[key], "after": "true"}
        s.write(key, "true")
    (s.STATE / "state.json").write_text(json.dumps(data))
    s.apply("setup")
    assert all(s.read(k) == "false" for k in s.LIVE_WINDOWS)
    assert s.state()["native_version"] == 2
print("profiles and outline migrations ok")
s.apply("focus")
assert s.read(s.ICONS) == "0"
s.apply("focus")
assert s.read(s.ICONS) == baseline[s.ICONS]
s.apply("restore")
assert s.read(s.HOTKEY) == s.STUDIO
assert s.read(s.native.PANELS) == [1]
assert not s.native.CSS.exists()
assert not (s.native.PANEL_DIR / "launcher-207/gold-207.desktop").exists()
s.apply("uninstall")
for key, before in baseline.items():
    assert s.read(key) == before, (key, s.read(key), before)
assert s.read(tab) is None and s.read(reverse) is None
s.write(tab, "custom-command")
s.write(s.HOTKEY, "other")
s.apply("setup")
assert s.read(s.HOTKEY) == "other" and s.read(tab) == "custom-command"
s.write(reverse, None)
s.apply("setup")
assert s.read(reverse) is None
print("PASS Ctrl+Tab defaults, existing bindings and user overrides")
s.write((s.PANEL, "/panels/panel-1/size", "uint"), "41")
s.apply("restore")
assert s.read((s.PANEL, "/panels/panel-1/size", "uint")) == "41"
print("focus, restore, custom settings + shortcut conflict ok")

# Do not rewrite hand-edited terminal settings or unrelated panels.
s.apply("dusk")
bg = ("xfce4-terminal", "/color-background", "string")
s.write(bg, "#123456")
s.apply("day")
assert s.read(bg) == "#123456"
s.apply("dusk")
assert s.read(bg) == "#123456"
print("PASS custom terminal palette retained")

import subprocess
subprocess.run(["box-wallpaper", "--force", s.MOON], check=True)
images = [("xfce4-desktop", prop, "string")
          for prop in s.xfconf("GetAllProperties", "(ss)", "xfce4-desktop", "/backdrop").unpack()[0]
          if prop.endswith("/last-image")]
assert len(images) >= 4
custom = "/usr/share/backgrounds/desktop/personal.png"
s.write(images[0], custom)
s.apply("day")
assert s.read(images[0]) == custom
assert all(s.read(k) == s.DAWN for k in images[1:])
s.write(images[1], s.MOON)
subprocess.run(["box-wallpaper"], check=True)
assert s.read(images[0]) == custom and s.read(images[1]) == s.DAWN
for mode, expected in [("dusk", s.MOON), ("day", s.DAWN), ("swift", s.MOON)]:
    s.apply(mode)
    assert all(s.read(k) == expected for k in images[1:])
    assert s.read(images[0]) == custom
print("PASS theme wallpapers, login persistence and per-workspace custom images")

# A legacy copy of the bundled wallpaper should continue to follow the theme.
import tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as directory:
    old = Path(directory) / "moonlit-goldcage.png"
    old.write_bytes(Path(s.MOON).read_bytes())
    s.LEGACY_MOON = str(old)
    assert s.managed_wallpaper(str(old))
    s.write(images[1], str(old))
    s.apply("day")
    assert s.read(images[1]) == s.DAWN
    old.write_bytes(b"personal image")
    assert not s.managed_wallpaper(str(old))
print("PASS legacy moonlit copy and custom image protection")
