"""Build an XFCE panel, not a resident dock process. Only touch stock layouts."""
from pathlib import Path
import hashlib
import subprocess

ASSETS = Path(__file__).resolve().parent
HOME = Path.home()
PANEL = "xfce4-panel"
PANELS = (PANEL, "/panels", "int[]")
PLUGINS = (PANEL, "/panels/panel-2/plugin-ids", "int[]")
PANEL_DIR = HOME / ".config/xfce4/panel"
CSS = HOME / ".config/gtk-3.0/gtk.css"
KEYS = "xfce4-keyboard-shortcuts"
BINDINGS = {
    ("xfwm4", "<Super>Left"): "tile_left_key",
    ("xfwm4", "<Super>Right"): "tile_right_key",
    ("xfwm4", "<Super>Up"): "tile_up_key",
    ("xfwm4", "<Super>Down"): "tile_down_key",
    ("commands", "<Primary><Alt>k"): "xfce4-appfinder",
    ("commands", "<Primary><Alt>e"): "thunar /workspace/code",
}


def panel_color(mode):
    return [0.96, 0.97, 0.99, 1.0] if mode == "day" else [0.075, 0.114, 0.17, 1.0]


def appearance(mode, read):
    dark = mode != "day"
    swift = mode == "swift"
    values = {
        ("xfwm4", "/general/cycle_preview", "bool"): "false",
        ("xfwm4", "/general/cycle_draw_frame", "bool"): "false",
        ("xfwm4", "/general/title_font", "string"): "Noto Sans Semi-Bold 10",
        ("xfwm4", "/general/tile_on_move", "bool"): "true",
        ("xfce4-desktop", "/desktop-icons/icon-size", "uint"): "36" if swift else "40",
        ("xfce4-desktop", "/desktop-icons/show-thumbnails", "bool"): "false",
    }
    # Keep the HiDPI window decoration chosen by the container.
    if read(("xfwm4", "/general/theme", "string")) in ("Default", "Greybird-dark", "Greybird"):
        values[("xfwm4", "/general/theme", "string")] = "Greybird-dark" if dark else "Greybird"
    for n, kind, props in (
        (2, "tasklist", {"show-handle": "false", "flat-buttons": "true", "window-scrolling": "false"}),
        (4, "pager", {"workspace-scrolling": "false"}),
    ):
        path = f"/plugins/plugin-{n}"
        if read((PANEL, path, "string")) == kind:
            values.update({(PANEL, path + "/" + k, "bool"): v for k, v in props.items()})
    if read((PANEL, "/plugins/plugin-4", "string")) == "pager":
        values[(PANEL, "/plugins/plugin-4/rows", "uint")] = "2"
    if read((PANEL, "/plugins/plugin-8", "string")) == "clock":
        values[(PANEL, "/plugins/plugin-8/digital-layout", "uint")] = "3"
        values[(PANEL, "/plugins/plugin-8/digital-time-format", "string")] = "%a, %b %d    ·    %H:%M"
        values[(PANEL, "/plugins/plugin-8/digital-time-font", "string")] = "Noto Sans Medium 10"
    if read((PANEL, "/panels/panel-1/size", "uint")) is not None:
        values[(PANEL, "/panels/panel-1/background-style", "uint")] = "1"
        values[(PANEL, "/panels/panel-1/background-rgba", "double[]")] = panel_color(mode)
    return values


def window_switching(read):
    # XFWM only grabs one accelerator per action. Keep Alt+Tab native and
    # dispatch its aliases via xfsettingsd after the shortcut grab releases.
    changes = {}
    for keys, action, chord in (
        (("<Primary>Tab", "<Control>Tab"), "cycle_windows_key", "alt+Tab"),
        (("<Primary><Shift>ISO_Left_Tab", "<Primary><Shift>Tab", "<Shift><Primary>Tab",
          "<Control><Shift>Tab", "<Shift><Control>Tab", "<Primary>ISO_Left_Tab"),
         "cycle_reverse_windows_key", "alt+shift+Tab"),
    ):
        existing = {}
        for group in ("commands", "xfwm4"):
            for key in keys:
                prop = (KEYS, f"/{group}/custom/{key}", "string")
                value = read(prop)
                if value is not None:
                    existing[prop] = value
        if any(not prop[1].startswith("/xfwm4/") or value != action
               for prop, value in existing.items()):
            continue
        changes.update(dict.fromkeys(existing))
        changes[(KEYS, "/commands/custom/" + keys[0], "string")] = (
            "/usr/bin/xdotool sleep 0.08 key --clearmodifiers " + chord)
    return changes


def shortcuts(read):
    changes = {}
    for (group, key), cmd in BINDINGS.items():
        if all(read((KEYS, f"/{g}/custom/{key}", "string")) is None for g in ("commands", "xfwm4")):
            changes[(KEYS, f"/{group}/custom/{key}", "string")] = cmd
    return changes


def terminal(read, mode, keys):
    # Preserve existing terminal colour schemes.
    name = "xfce4-terminal"
    for field in ("color-background", "color-foreground", "color-palette", "color-use-theme",
                  "color-cursor", "color-cursor-use-default"):
        key = (name, "/" + field, "bool" if field in ("color-use-theme", "color-cursor-use-default") else "string")
        current = read(key)
        if current is not None and current != keys.get("|".join(key), {}).get("after"):
            return {}
    light = mode == "day"
    return {
        (name, "/color-use-theme", "bool"): "false",
        (name, "/color-background", "string"): "#f8fafc" if light else "#101622",
        (name, "/color-foreground", "string"): "#192b42" if light else "#edf2fb",
        (name, "/color-cursor-use-default", "bool"): "false",
        (name, "/color-cursor", "string"): "#81500d" if light else "#f5be75",
        (name, "/color-palette", "string"):
            ("#1b293d;#a52837;#126340;#895300;#1851a3;#7238a1;#006373;#627182;"
             "#506076;#c52d49;#147550;#975a00;#245bcc;#8642b3;#00697a;#354866") if light else
            "#352e40;#ff8789;#89d5ac;#f2be79;#8dbbff;#ccabff;#75dada;#e1dbe6;"
            "#93899f;#ffabaa;#adf1c7;#ffdb99;#b2ceff;#e0c8ff;#a4efef;#fff6ed",
    }


def dock(read):
    """Return properties and local files for an unoccupied panel-2 only."""
    if read(PANELS) != [1] or read((PANEL, "/panels/panel-1/plugin-ids", "int[]")) != list(range(1, 11)):
        return {}, {}
    if read(PLUGINS) is not None or read((PANEL, "/panels/panel-2/position", "string")) is not None:
        return {}, {}
    apps = HOME / ".local/share/applications"

    def launch(*names):
        for name in names:
            path = apps / (name + ".desktop")
            if path.is_file():
                return f'gio launch "{path}"'
        return None

    pins = [
        ("Files", "files", "thunar"),
        ("Browser", "web", launch("google-chrome", "com.google.Chrome", "chromium")),
        ("Terminal", "terminal", "xfce4-terminal --working-directory=/workspace/code"),
        None,
        ("Claude", "claude-desktop", launch("com.anthropic.Claude", "claude-desktop")),
        ("Claude Code", "code", launch("claude-code")),
        ("Codex", "codex", "xfce4-terminal --title=Codex --execute /usr/local/bin/box-codex"),
        None,
        ("Studio", "studio", "/usr/local/bin/box-studio"),
        ("Find Applications", "search", "xfce4-appfinder"),
        ("Show Desktop", "workspace", None),
    ]
    values, files, ids = {}, {}, []
    for n, pin in enumerate(pins, 201):
        base = f"/plugins/plugin-{n}"
        folder = PANEL_DIR / f"launcher-{n}"
        if read((PANEL, base, "string")) is not None or (folder.exists() and any(folder.iterdir())):
            return {}, {}
        if not pin:
            values[(PANEL, base, "string")] = "separator"
            values[(PANEL, base + "/style", "uint")] = "1"
        elif pin[0] == "Show Desktop":
            values[(PANEL, base, "string")] = "showdesktop"
        else:
            label, icon, command = pin
            if not command:
                continue
            if icon == "studio":
                icon = ASSETS / "studio.png"
            elif icon != "claude-desktop":
                icon = ASSETS / "dock" / (icon + ".png")
            file = folder / f"gold-{n}.desktop"
            files[file] = (f"[Desktop Entry]\nType=Application\nName={label}\n"
                           f"Exec={command}\nIcon={icon}\nTerminal=false\n")
            values[(PANEL, base, "string")] = "launcher"
            values[(PANEL, base + "/items", "string[]")] = [file.name]
        ids.append(n)
    for prop, kind, val in (
        ("position", "string", "p=10;x=0;y=0"), ("length", "uint", "1"),
        ("position-locked", "bool", "true"), ("size", "uint", "56"),
        ("icon-size", "uint", "40"), ("autohide-behavior", "uint", "1"),
        ("popdown-speed", "uint", "0"), ("background-style", "uint", "1"),
        ("background-rgba", "double[]", [0.115, 0.086, 0.135, 1.0]),
    ):
        values[(PANEL, "/panels/panel-2/" + prop, kind)] = val
    values[PLUGINS] = ids
    values[PANELS] = [1, 2]
    if not CSS.exists():
        files[CSS] = f'@import url("{(ASSETS / "panel.css").as_uri()}");\n'
    return values, files


def digest(content):
    return hashlib.sha256(content).hexdigest()


def generated_files(data):
    """Undo only our own, unmodified files and never trust paths outside HOME."""
    result = {}
    for relative, sha in data.get("native_files", {}).items():
        path = HOME / relative
        if path != CSS and not (path.parent.parent == PANEL_DIR and path.name.startswith("gold-")):
            continue
        if path.is_file() and not path.is_symlink() and digest(path.read_bytes()) == sha:
            result[path] = None
    return result


def refresh_panel():
    # The running panel does not notice a changed /panels array until reload.
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    active = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus",
                           "org.freedesktop.DBus", "NameHasOwner",
                           GLib.Variant("(s)", ("org.xfce.Panel",)), None, 0, 3000, None)
    if active.unpack()[0]:
        subprocess.run(["xfce4-panel", "--restart"], check=True, timeout=8)


def editor_pin(ids, read):
    """Use a new ID so existing launchers and their settings never move."""
    base = "/plugins/plugin-212"
    folder = PANEL_DIR / "launcher-212"
    if not ids or 207 not in ids or 212 in ids or folder.exists() or read((PANEL, base, "string")) is not None:
        return {}, {}
    ids = list(ids)
    ids.insert(ids.index(207) + 1, 212)
    file = folder / "gold-212.desktop"
    return {(PANEL, base, "string"): "launcher",
            (PANEL, base + "/items", "string[]"): [file.name],
            PLUGINS: ids}, {file: """[Desktop Entry]
Type=Application
Name=Visual Studio Code
Exec=/usr/local/bin/code /workspace/code
Icon=/opt/vscode/resources/app/resources/linux/code.png
Terminal=false
"""}
