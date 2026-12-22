"""XFCE session preferences. Capture only touched keys; never replace a channel."""
from pathlib import Path
import fcntl
import json
from gi.repository import Gio, GLib
import native_desktop as native

HOME = Path.home()
STATE = HOME / ".local/state/goldcage-studio"
PANEL = "xfce4-panel"
HOTKEY = ("xfce4-keyboard-shortcuts", "/commands/custom/<Primary><Alt>g", "string")
ICONS = ("xfce4-desktop", "/desktop-icons/style", "int")
STUDIO = "/usr/local/bin/box-studio"
MODES = {"dusk": "Dark", "day": "Light", "swift": "Compact"}


# With compositing off, XFWM outline operations grab X11 and can block
# the remote client's mouse release, leaving the entire session frozen.
LIVE_WINDOWS = {("xfwm4", "/general/" + name, "bool"): "false"
                for name in ("box_move", "box_resize")}


# Query the running session directly. No process per property, no parsing localized output.
def xfconf(method, types, *params):
    return Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
        "org.xfce.Xfconf", "/org/xfce/Xfconf", "org.xfce.Xfconf", method,
        GLib.Variant(types, params), None, 0, 4000, None)


def read(key):
    channel, path, _ = key
    try:
        value = xfconf("GetProperty", "(ss)", channel, path).unpack()[0]
    except GLib.Error as exc:
        if Gio.DBusError.get_remote_error(exc) in ("org.xfce.Xfconf.Error.PropertyNotFound",
                                                   "org.xfce.Xfconf.Error.ChannelNotFound"):
            return None
        raise
    if isinstance(value, bool):
        return "true" if value else "false"
    return value if isinstance(value, list) else str(value)


def variant(kind, value):
    if kind.endswith("[]"):
        return GLib.Variant("av", [variant(kind[:-2], x) for x in value])
    code, convert = {"string": ("s", str), "uint": ("u", int), "int": ("i", int),
                     "double": ("d", float), "bool": ("b", lambda x: x == "true")}[kind]
    return GLib.Variant(code, convert(value))


def write(key, value):
    channel, path, kind = key
    if value is None:
        xfconf("ResetProperty", "(ssb)", channel, path, False)
    else:
        xfconf("SetProperty", "(ssv)", channel, path, variant(kind, value))


DESKTOP_BEHAVIOR = {
    ("xfwm4", "/general/use_compositing", "bool"): "true",
    ("xfwm4", "/general/scroll_workspaces", "bool"): "false",
}


DAWN = "/usr/local/share/studio/dawn.png"
MOON = "/usr/share/backgrounds/desktop/moonlit-goldcage.png"
LEGACY_MOON = "/config/Pictures/moonlit-goldcage.png"


def managed_wallpaper(value):
    if value in (DAWN, MOON):
        return True
    if value != LEGACY_MOON:
        return False
    try:
        import hashlib
        with Path(value).open("rb") as old, Path(MOON).open("rb") as current:
            return hashlib.file_digest(old, "sha256").digest() == hashlib.file_digest(
                current, "sha256").digest()
    except OSError:
        return False


def wallpaper_changes(mode):
    # XFCE owns the monitor and workspace names. Respect per-workspace overrides.
    channel = "xfce4-desktop"
    target = DAWN if mode == "day" else MOON
    if not Path(target).is_file():
        return {}
    try:
        values = xfconf("GetAllProperties", "(ss)", channel, "/backdrop").unpack()[0]
    except GLib.Error as exc:
        if Gio.DBusError.get_remote_error(exc) in ("org.xfce.Xfconf.Error.PropertyNotFound",
                                                   "org.xfce.Xfconf.Error.ChannelNotFound"):
            return {}
        raise
    return {(channel, key, "string"): target for key, value in values.items()
            if key.endswith("/last-image") and managed_wallpaper(value) and value != target}


def settings(mode):
    swift = mode == "swift"
    dark = mode != "day"
    result = {
        ("xsettings", "/Net/ThemeName", "string"): "Greybird-dark" if dark else "Greybird",
        ("xsettings", "/Gtk/EnableAnimations", "bool"): "false",
        ("xsettings", "/Xft/Antialias", "int"): "1",
        ("xsettings", "/Xft/Hinting", "int"): "1",
        ("xsettings", "/Xft/HintStyle", "string"): "hintslight",
        ("xsettings", "/Xft/RGBA", "string"): "none",
        **DESKTOP_BEHAVIOR,
        **LIVE_WINDOWS,
    }
    if read((PANEL, "/panels/panel-1/size", "uint")) is not None:
        result.update({
            (PANEL, "/panels/dark-mode", "bool"): "true" if dark else "false",
            (PANEL, "/panels/panel-1/size", "uint"): "30" if swift else "36",
            (PANEL, "/panels/panel-1/icon-size", "uint"): "18" if swift else "22",
        })
    if read((PANEL, "/plugins/plugin-1", "string")) == "applicationsmenu":
        result.update({
            (PANEL, "/plugins/plugin-1/button-icon", "string"): "/usr/local/share/studio/studio.png",
            (PANEL, "/plugins/plugin-1/button-title", "string"): "Applications",
            (PANEL, "/plugins/plugin-1/show-button-title", "bool"): "true",
        })
    result.update(native.appearance(mode, read))
    return result


def state():
    file = STATE / "state.json"
    return json.loads(file.read_text()) if file.exists() else {"keys": {}}


def apply(action):
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "settings.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = state()
        keys = data["keys"]
        changes, files = {}, {}
        if action == "setup":
            migrate_tabs = not data.get("window_switching")
            if migrate_tabs:
                changes.update(native.window_switching(read))
                data["window_switching"] = 1
            # Upgrade existing Studio profiles once, respecting later manual changes.
            if data.get("mode") and not data.get("desktop_behavior"):
                for key, value in DESKTOP_BEHAVIOR.items():
                    record = keys.get("|".join(key))
                    if not record or read(key) == record["after"]:
                        changes[key] = value
                data["desktop_behavior"] = 1
            # Repair only outline settings previously enabled by Studio.
            for key, value in LIVE_WINDOWS.items():
                record = keys.get("|".join(key), {})
                if record.get("after") == "true" and read(key) == "true":
                    changes[key] = value
            if data.get("native_version") == 2:
                if not changes and not migrate_tabs:
                    return
                action = "migrate"
        if action == "setup" and data.get("native_version") == 1:
            ids = read(native.PLUGINS)
            if ids == keys.get("|".join(native.PLUGINS), {}).get("after") and data.get("native_files"):
                pins, files = native.editor_pin(ids, read)
                changes.update(pins)
                data["native_files"].update({str(f.relative_to(HOME)): native.digest(v.encode())
                                             for f, v in files.items()})
            data["native_version"] = 2
            action = "migrate"
        if action in ("low", "high", "custom"):
            data["performance"] = action
            service = ("xfce4-appfinder", "/enable-service", "bool")
            record = keys.get("|".join(service))
            if action == "low":
                changes[service] = "false"
            elif record and read(service) == record["after"]:
                changes[service] = record["before"]
        elif action == "migrate":
            pass
        elif action == "setup":
            if not data.get("installed") and read(HOTKEY) is None:
                changes[HOTKEY] = STUDIO
            stock = (not data.get("installed") and
                     read((PANEL, "/panels/panel-1/size", "uint")) == "26" and
                     read(("xsettings", "/Net/ThemeName", "string")) == "Greybird-dark" and
                     read((PANEL, "/plugins/plugin-1/button-icon", "string")) is None)
            if stock or data.get("mode") in MODES:
                mode = data.get("mode", "dusk")
                # During migration, keep manual changes made since the last profile.
                for key, val in settings(mode).items():
                    record = keys.get("|".join(key))
                    if record is None or read(key) == record["after"]:
                        changes[key] = val
                data["mode"] = mode
            data["installed"] = True
            data["native_version"] = 2
        elif action in MODES:
            changes = settings(action)
            changes.update(wallpaper_changes(action))
            data["mode"] = action
        elif action == "focus":
            original = keys.get("|".join(ICONS), {}).get("before")
            changes[ICONS] = (original if original != "0" else "2") if read(ICONS) == "0" else "0"
        elif action in ("restore", "uninstall"):
            # A user-rearranged dock is no longer ours to remove.
            customized = any(read(k) != keys["|".join(k)]["after"]
                             for k in (native.PANELS, native.PLUGINS) if "|".join(k) in keys)
            for name, record in list(keys.items()):
                key = tuple(name.split("|"))
                if action == "restore" and key == HOTKEY:
                    continue
                if customized and key[0] == PANEL and (key == native.PANELS or
                        key[1].startswith(("/panels/panel-2/", "/plugins/plugin-20", "/plugins/plugin-21"))):
                    continue
                if read(key) == record["after"]:
                    changes[key] = record["before"]
                del keys[name]
            if not customized:
                files = native.generated_files(data)
                data.pop("native_files", None)
            data.pop("desktop_behavior", None)
            data.pop("mode", None)
            data.pop("performance", None)
            if action == "uninstall":
                data.pop("installed", None)
                data.pop("native_version", None)
                data.pop("window_switching", None)
        else:
            raise ValueError(action)

        if (action == "setup" or action in MODES) and data.get("mode"):
            data["desktop_behavior"] = 1
            changes.update(native.shortcuts(read))
            changes.update(native.terminal(read, data["mode"], keys))
            if not data.get("native_files"):
                dock, files = native.dock(read)
                pins, extra = native.editor_pin(dock.get(native.PLUGINS), read)
                dock.update(pins)
                files.update(extra)
                changes.update(dock)
                data["native_files"] = {str(f.relative_to(HOME)): native.digest(v.encode())
                                        for f, v in files.items()}

            # Only recolor the dock we installed, never an unrelated panel-2.
            dock_key = (PANEL, "/panels/panel-2/background-rgba", "double[]")
            record = keys.get("|".join(dock_key))
            if native.PLUGINS in changes or (
                    record and read(dock_key) == record["after"] and
                    read(native.PLUGINS) == keys.get("|".join(native.PLUGINS), {}).get("after")):
                changes[dock_key] = native.panel_color(data["mode"])

        if action in ("low", "high", "custom"):
            changes.update(LIVE_WINDOWS)
        undo, prior = {}, {}
        try:
            for path, text in files.items():
                if text is None:
                    if path == native.CSS:
                        prior[path] = path.read_bytes()
                        path.unlink()
                    continue
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("x") as out:
                        prior[path] = None
                        out.write(text)
                    if path.suffix == ".desktop":
                        path.chmod(0o755)
            for key, value in changes.items():
                previous = read(key)
                if previous == value:
                    continue
                name = "|".join(key)
                if action not in ("restore", "uninstall"):
                    if name not in keys or previous != keys[name]["after"]:
                        keys[name] = {"before": previous}
                    keys[name]["after"] = value
                write(key, value)
                undo[key] = previous
            temp = STATE / "state.tmp"
            temp.write_text(json.dumps(data, indent=2))
            temp.replace(STATE / "state.json")
        except Exception:
            for key, previous in reversed(undo.items()):
                write(key, previous)
            for path, content in prior.items():
                if content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.write_bytes(content)
            raise
        if native.PANELS in undo or native.PLUGINS in undo:
            native.refresh_panel()
        if files and action in ("restore", "uninstall"):
            # Avoid racing the old panel file monitors during removal.
            import time
            time.sleep(0.4)
            for path in files:
                path.unlink(missing_ok=True)


SECTIONS = {"welcome": "Welcome", "resources": "Resource trends", "apps": "Quick launch",
            "workspace": "Projects & services", "folders": "Folders"}


def dashboard_settings():
    defaults = {"transparency": 50, "order": list(SECTIONS), "hidden": []}
    try:
        data = json.loads((STATE / "dashboard.json").read_text())
    except (OSError, ValueError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    level = data.get("transparency")
    if type(level) is int and 0 <= level <= 100:
        defaults["transparency"] = level
    for key in ("order", "hidden"):
        values = data.get(key)
        if isinstance(values, list):
            valid = list(dict.fromkeys(v for v in values if isinstance(v, str) and v in SECTIONS))
            if key == "order":
                defaults[key] = valid + [v for v in SECTIONS if v not in valid]
            elif len(valid) < len(SECTIONS):
                defaults[key] = valid
    return defaults


def save_dashboard(data):
    STATE.mkdir(parents=True, exist_ok=True)
    temp = STATE / "dashboard.tmp"
    temp.write_text(json.dumps(data))
    temp.replace(STATE / "dashboard.json")


def language():
    try:
        return "zh" if (STATE / "language").read_text().strip() == "zh" else "en"
    except (OSError, UnicodeError):
        return "en"


def save_language(value):
    STATE.mkdir(parents=True, exist_ok=True)
    temp = STATE / "language.tmp"
    temp.write_text(value)
    temp.replace(STATE / "language")
