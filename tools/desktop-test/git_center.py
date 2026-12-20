"""Exercise the full workflow against a disposable local bare remote."""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/usr/local/share/studio")
import studio_git as g

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    origin = root / "remote.git"
    repo = root / "my repo"
    subprocess.run(["git", "init", "--bare", "-q", "-b", "main", origin], check=True)
    g.clone(str(origin), str(repo))
    def git(*args):
        return g.run(repo, *args)
    git("config", "user.name", "Studio")
    git("config", "user.email", "demo@example.invalid")
    name = ":(glob)*"
    (repo / name).write_text("first")
    (repo / "other").write_text("skip")
    g.stage(repo, name)
    assert g.staged(repo) == [name]
    g.unstage(repo, name)
    assert not g.staged(repo)
    g.stage(repo, name)
    g.commit(repo, "initial", [name])
    g.sync(repo, "push", "main")
    assert "initial" in g.history(repo)
    (repo / name).write_text("second")
    assert "+second" in g.diff(repo, name, False)
    g.stage(repo, name)
    assert "+second" in g.diff(repo, name, True)
    g.stage(repo, "other")
    for fn in [lambda: g.commit(repo,"wrong",[name]), lambda: g.sync(repo,"pull","main"),
               lambda: g.sync(repo,"push","elsewhere"), lambda: g.clone("ext::bad", str(root/"bad"))]:
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError("unsafe operation accepted")
    g.unstage(repo, "other")
    g.stash(repo)
    assert not g.changes(repo)
    g.sync(repo, "fetch", "main")
    g.sync(repo, "pull", "main")
    g.apply_stash(repo, g.stashes(repo)[0][0])
    assert (repo / "other").exists() and g.stashes(repo)
    print("PASS Git clone, literal paths, staged snapshot, diff, commit, sync guards and stash recovery")
