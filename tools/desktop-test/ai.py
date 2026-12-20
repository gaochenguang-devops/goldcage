"""Exercise version probes and project launches without real accounts or a network."""
import os
from pathlib import Path
import runpy
import time
from unittest.mock import patch

home = Path.home()
assert str(home).startswith("/tmp/tmp.") and os.environ["XDG_RUNTIME_DIR"] == str(home / "run")
ui = runpy.run_path("/usr/local/bin/box-studio", run_name="ai_test")
ai, Gtk = ui["ai"], ui["Gtk"]
tools = home / ".local/bin"
tools.mkdir(parents=True, exist_ok=True)
os.environ["OPENAI_API_KEY"] = "test-marker"
os.environ["ANTHROPIC_API_KEY"] = "test-marker"


def script(name, body):
    path = tools / name
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)
    return str(path)


with patch.object(ai, "executable", return_value=None):
    assert ai.probe("Claude Code") == (None, "Not installed", "")
script("claude", "exit 17")
assert ai.probe("Claude Code")[1:] == ("Version check failed", "17")
script("claude", "exec sleep 3")
assert ai.probe("Claude Code", timeout=.1)[1] == "Version check timed out"
script("claude", "echo 'unrelated output'")
assert ai.probe("Claude Code")[1:] == ("Unknown version", "")
claude = script("claude", "echo '2.1.1 (Claude Code)'")
codex = script("codex", """
if test "$1" != --version; then
    pwd > "$HOME/launched-from"
    exit 17
fi
test "$HOME" = "$PWD" && test "$HOME" = "$CODEX_HOME" || exit 2
test -z "$OPENAI_API_KEY$ANTHROPIC_API_KEY" || exit 3
echo 'codex-cli 1.2.3'
""")
assert ai.probe("Codex") == (codex, "Installed", "1.2.3")
print("PASS offline CLI checks, isolated environment, missing, timeout, exit and invalid version")

app = Gtk.Application(application_id="org.goldcage.AITests")
app.register(None)
window = ui["Studio"](app)
project = home / "示例 project ; test"
project.mkdir()
window.remember(str(project))
window.tabs[6].clicked()


def wait():
    until = time.monotonic() + 8
    while time.monotonic() < until:
        Gtk.main_iteration_do(False)
        time.sleep(.005)
        if window.ai_refresh.get_sensitive():
            return
    raise AssertionError("probe timeout")


wait()
assert window.ai_paths.get_active_id() == str(project)
assert window.ai_cards["Codex"][0].get_text().endswith("1.2.3")
assert window.ai_paths.set_active_id(str(home))
assert window.paths.get_active_id() == str(home)
window.ai_paths.set_active_id(str(project))
for title, exe in (("Codex", codex), ("Claude Code", claude)):
    with patch("subprocess.Popen") as launch:
        window.ai_cards[title][2].clicked()
        launch.assert_called_once_with(["xfce4-terminal", "--working-directory=" + str(project),
                                        "--hold", "--execute", exe], cwd=str(project))
window.ai_cards["Codex"][2].clicked()
marker = home / "launched-from"
deadline = time.monotonic() + 6
while time.monotonic() < deadline and not marker.exists():
    Gtk.main_iteration_do(False)
    time.sleep(.01)
assert marker.read_text().strip() == str(project)
print("PASS real terminal launched stub CLI in selected folder")
with patch.object(ai, "executable", return_value=None):
    window.ai_refresh.clicked()
    wait()
    assert window.desktop_status.get_text().startswith("Installed")
    assert window.desktop_open.get_sensitive()
    with patch.object(window, "launch") as launch:
        window.desktop_open.clicked()
        assert ui["APPS"][launch.call_args.args[0]][0] == "Claude"
    print("PASS installed Claude Desktop with missing Claude Code CLI")
    assert not window.ai_cards["Codex"][2].get_sensitive()
    assert window.ai_cards["Claude Code"][2].get_child().get_text() == "Set up"
project.rmdir()
with patch("subprocess.Popen") as launch:
    window.ai_cards["Claude Code"][2].clicked()
    launch.assert_not_called()
assert window.message.get_text() == "Folder no longer exists"
window = window.switch_language()
wait()
assert window.heading.get_text() == "AI 工具"
assert "已安装" in window.ai_cards["Claude Code"][0].get_text()
window.destroy()
print("PASS AI tools selection, literal project paths, both launches, missing folder and language")
