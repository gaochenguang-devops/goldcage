"""Run with isolate.sh, using disposable Git repositories only."""
from pathlib import Path
import os
import subprocess
import sys

assert os.environ["HOME"].startswith("/tmp/tmp.")
sys.path.insert(0, "/usr/local/share/studio")
from studio_projects import add_tree, worktrees

repo = Path.home() / "示例 repo"
repo.mkdir()


def git(*args):
    return subprocess.check_output(["git", "-c", "user.name=Test", "-c",
                                    "user.email=test@example.invalid", *args], cwd=repo)


def reject(branch, dest):
    try:
        add_tree(str(repo), branch, str(dest))
    except ValueError:
        return
    raise AssertionError(branch)


git("init", "-q", "-b", "main")
dest = repo.parent / "新 worktree"
reject("unborn", dest)
file = repo / "file"
file.write_text("original")
git("add", ".")
git("commit", "-qm", "base")
file.write_text("staged")
git("add", ".")
file.write_text("unstaged")
(repo / "new").touch()
before = git("status", "--porcelain")
reject("main", dest)
reject("-bad", dest)
reject("bad name", dest)
reject("nested", repo / "nested")
reject("existing", repo.parent)
assert not dest.exists()
add_tree(str(repo), "feature/demo", str(dest))
assert (dest / "file").read_text() == "original"
assert not (dest / "new").exists()
assert (str(dest), "feature/demo") in worktrees(str(repo))
assert (str(repo), "main") in worktrees(str(dest))
reject("other", dest)
assert file.read_text() == "unstaged" and git("status", "--porcelain") == before
assert git("show", ":file") == b"staged"
print("PASS worktree branch, path, unborn HEAD, linked directories and pending changes")
