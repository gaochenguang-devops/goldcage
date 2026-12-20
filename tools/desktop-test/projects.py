"""Run with isolate.sh inside the test image."""
import os
from pathlib import Path
import runpy
import subprocess
import time
import threading
from unittest.mock import patch

assert os.environ["HOME"].startswith("/tmp/tmp.")
assert os.environ["XDG_RUNTIME_DIR"] == os.environ["HOME"] + "/run"
studio = runpy.run_path("/usr/local/bin/box-studio", run_name="test_studio")
Gtk = studio["Gtk"]
projects = studio["projects"]
app = Gtk.Application(application_id="org.goldcage.TestProjects")
app.register(None)
root = Path.home()
repo = root / "示例 project"
repo.mkdir()


def git(*args):
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    *args], cwd=repo, check=True)


def wait_for(text):
    until = time.monotonic() + 6
    while time.monotonic() < until:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        if text in window.git_state.get_text():
            return
        time.sleep(.02)
    raise AssertionError(window.git_state.get_text())


git("init", "-q", "-b", "main")
file = repo / "示例.txt"
file.write_text("first")
git("add", ".")
git("commit", "-qm", "initial")
assert "main · clean" in projects.git_summary(repo)
git("checkout", "-q", "--detach")
assert "Detached HEAD " + subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo,
                                             text=True)[:8] in projects.git_summary(repo)
git("checkout", "-q", "main")
git("tag", "v1")
git("branch", "baseline")
git("branch", "--set-upstream-to=baseline", "main")
git("commit", "--allow-empty", "-qm", "ahead")
assert "ahead 1" in projects.git_summary(repo)
git("checkout", "-q", "baseline")
git("branch", "--set-upstream-to=main", "baseline")
assert "behind 1" in projects.git_summary(repo)
git("checkout", "-q", "main")
git("branch", "--unset-upstream")
print("PASS local upstream divergence in both directions")
(repo / "? old").write_text("rename")
git("add", ".")
git("commit", "-qm", "before rename")
git("mv", "? old", "new name")
assert projects.git_summary(repo).endswith("staged 1")
git("commit", "-qm", "rename")
print("PASS rename source is not counted as an untracked file")
file.write_text("second")
git("add", ".")
file.write_text("third")
(repo / "new").touch()
window = studio["Studio"](app)
window.page(2)
window.remember(str(repo))
wait_for("staged 1  modified 1  untracked 1")
window.favorite.clicked()
assert window.paths.get_active_id() == str(repo)
assert window.paths.get_active_text().startswith("★")
with patch("subprocess.Popen") as launch:
    window.project_action("Codex")
    assert launch.call_args.kwargs["cwd"] == str(repo)
    assert "--working-directory=" + str(repo) in launch.call_args.args[0]
# Finish the old request after the new one. A late response must not replace it.
started = threading.Event()
release = threading.Event()
original = projects.git_summary


def slow(path):
    if path == str(repo):
        started.set()
        release.wait(3)
        return "stale"
    return original(path)


with patch.object(projects, "git_summary", slow):
    window.project_changed()
    deadline = time.monotonic() + 3
    while not started.is_set() and time.monotonic() < deadline:
        Gtk.main_iteration_do(False)
        time.sleep(.01)
    assert started.is_set()
    window.remember(str(root))
    wait_for("Folder")
    release.set()
    until = time.monotonic() + .3
    while time.monotonic() < until:
        Gtk.main_iteration_do(False)
        time.sleep(.01)
    assert "Folder" in window.git_state.get_text()
for i in range(12):
    path = root / str(i)
    path.mkdir()
    window.remember(str(path))
wait_for("Folder")
assert len(projects.load_paths(window.history)) == 10
window.destroy()
window = studio["Studio"](app)
window.page(2)
assert window.paths.get_active_id() == str(repo)
wait_for("staged 1")
assert window.new_tree.get_sensitive()
assert window.ref_choice.get_active_id() == "refs/heads/main"
assert window.ref_choice.set_active_id("refs/tags/v1")
assert window.ref_switch.get_sensitive()


def answer(response):
    dialog = next(d for d in Gtk.Window.list_toplevels()
                  if isinstance(d, Gtk.Dialog) and d.get_title() == "New worktree")
    entries = [w for w in dialog.get_content_area().get_children() if isinstance(w, Gtk.Entry)]
    entries[0].set_text("feature/studio")
    dialog.response(response)
    return False


target = root / (repo.name + "-feature-studio")
studio["GLib"].idle_add(answer, Gtk.ResponseType.CANCEL)
window.new_tree.clicked()
assert not target.exists() and not window.tree_busy
studio["GLib"].idle_add(answer, Gtk.ResponseType.OK)
window.new_tree.clicked()
wait_for("feature/studio")
assert window.paths.get_active_id() == str(target)
assert not (target / "new name").exists()
git("branch", "review", "main")
window.project_changed()
wait_for("feature/studio")
assert window.ref_choice.set_active_id("refs/tags/v1")
window.ref_switch.clicked()
wait_for("Detached HEAD")
assert window.ref_choice.set_active_id("refs/heads/review")
window.ref_switch.clicked()
wait_for("review · clean")
assert (target / "new name").exists()
window.ref_choice.set_active_id("refs/heads/feature/studio")
window.ref_switch.clicked()
wait_for("feature/studio")
print("PASS Studio tag checkout, branch switch and worktree from tag")
assert window.tree_paths.set_active_id(str(repo))
window.switch_tree.clicked()
wait_for("staged 1")
assert window.paths.get_active_id() == str(repo)
assert file.read_text() == "third"
cards = window.card_strip.get_children()
assert cards[0].get_style_context().has_class("selected")
assert cards[1].get_tooltip_text() == str(target)
cards[1].clicked()
wait_for("feature/studio")
assert window.paths.get_active_id() == str(target)
window.card_strip.get_children()[1].clicked()
wait_for("staged 1")
assert window.paths.get_active_id() == str(repo)
missing = root / "missing project"
window.favorites.append(str(missing))
window.refresh_paths(str(repo))
window.card_strip.get_children()[1].clicked()
wait_for("Folder unavailable")
assert not window.new_tree.get_sensitive()
window.favorite.clicked()
wait_for("staged 1")
print("PASS project cards, worktree switching and stale favorite removal")
print("PASS Studio create, cancel and switch Git worktrees")
window.favorite.clicked()
assert not projects.load_paths(window.favorites_file)
window.destroy()
print("PASS Studio Git summaries, path selection, Codex command, favorites and history")
