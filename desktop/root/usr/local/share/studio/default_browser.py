"""Set XFCE and MIME defaults once per browser, using the desktop launcher."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from gi.repository import Gio


def configure():
    home = Path.home()
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    state = home / ".local/state/goldcage-studio/default-browser"
    for binary, name in (("google-chrome-stable", "google-chrome"), ("chromium", "chromium")):
        launcher = data / "applications" / (name + ".desktop")
        if shutil.which(binary) and launcher.is_file():
            break
    else:
        return

    # XFCE's system helper runs the bare binary, bypassing box-launchers flags.
    helper = data / "xfce4/helpers" / launcher.name
    if state.is_file() and state.read_text().strip() == name and helper.exists():
        return
    helper.parent.mkdir(parents=True, exist_ok=True)
    command = f'/usr/bin/gio launch "{launcher}"'
    with tempfile.TemporaryDirectory(dir=helper.parent) as tmp:
        pending = Path(tmp) / launcher.name
        pending.write_text(f"""[Desktop Entry]
Type=X-XFCE-Helper
Name={"Google Chrome" if name == "google-chrome" else "Chromium"}
Icon={name}
X-XFCE-Category=WebBrowser
X-XFCE-Commands={command};
X-XFCE-CommandsWithParameter={command} "%s";
""")
        pending.replace(helper)
    subprocess.run(["xdg-settings", "set", "default-web-browser", launcher.name],
                   env=dict(os.environ, XDG_CURRENT_DESKTOP="XFCE"), check=True)
    app = Gio.DesktopAppInfo.new(launcher.name)
    if app is None:
        raise RuntimeError(f"Invalid browser launcher: {launcher}")
    for mime in ("x-scheme-handler/http", "x-scheme-handler/https", "text/html", "application/xhtml+xml"):
        app.set_as_default_for_type(mime)
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(name + "\n")


if __name__ == "__main__":
    configure()
