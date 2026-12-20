"""Local project history and read-only Git summaries for Studio."""
from pathlib import Path
import os
from studio_i18n import tr
import subprocess


def load_paths(file):
    try:
        paths = file.read_text().splitlines()
    except (OSError, UnicodeError):
        return []
    return list(dict.fromkeys(p for p in paths if Path(p).is_absolute() and "\0" not in p))


def save_paths(file, paths):
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_text("\n".join(paths))
    tmp.replace(file)


def git_summary(path):
    if not path or not Path(path).is_dir():
        return tr("Folder unavailable")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    try:
        result = subprocess.run(
            ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false",
             "status", "--porcelain=v2", "--branch", "-z", "--untracked-files=normal",
             "--ignore-submodules=all"], cwd=path, env=env, capture_output=True, timeout=5)
    except subprocess.TimeoutExpired:
        return tr("Git timed out. Refresh to retry.")
    except OSError:
        return tr("Cannot run Git. Check installation and permissions.")
    if result.returncode:
        if b"not a git repository" in result.stderr:
            return tr("Folder · No Git repository")
        return tr("Cannot read repository. Run git status for details.")

    branch, oid, tracking = "", "", ""
    counts = dict(staged=0, changed=0, untracked=0, conflicts=0)
    entries = iter(result.stdout.split(b"\0"))
    for entry in entries:
        if entry.startswith(b"# branch.head "):
            branch = entry[14:].decode("utf-8", "replace")
        elif entry.startswith(b"# branch.oid "):
            oid = entry[13:21].decode("ascii", "replace")
        elif entry.startswith(b"# branch.ab "):
            ahead, behind = entry.split()[-2:]
            tracking = "  ".join(f"{tr(title)} {int(n)}" for title, n in
                                 (("ahead", ahead[1:]), ("behind", behind[1:])) if int(n))
        elif entry.startswith((b"1 ", b"2 ")):
            if entry.startswith(b"2 "):
                next(entries, None)  # The original path may itself resemble a status record.
            counts["staged"] += entry[2:3] != b"."
            counts["changed"] += entry[3:4] != b"."
        elif entry.startswith(b"? "):
            counts["untracked"] += 1
        elif entry.startswith(b"u "):
            counts["conflicts"] += 1
    if branch == "(detached)":
        branch = tr("Detached HEAD") + " " + oid
    parts = [f"{tr(name)} {counts[key]}" for key, name in
             (("conflicts", "conflicts"), ("staged", "staged"), ("changed", "modified"),
              ("untracked", "untracked")) if counts[key]]
    status = "  ".join(parts) or tr("clean")
    return " · ".join(filter(None, ("Git", branch, tracking, status)))


def _git(path, *args, timeout=5):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    try:
        result = subprocess.run(
            ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false",
             "-c", "core.hooksPath=/dev/null", *args], cwd=path, env=env,
            capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ValueError(tr("Git timed out. Check git worktree list before retrying.")) from None
    if result.returncode:
        raise ValueError(result.stderr.strip()[-300:] or tr("Git command failed"))
    return result.stdout


def worktrees(path):
    result = []
    for record in _git(path, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        fields = record.split("\0")
        if not fields[0].startswith("worktree ") or "bare" in fields:
            continue
        directory = fields[0][9:]
        branch = next((v[len("branch refs/heads/"):] for v in fields
                       if v.startswith("branch refs/heads/")), tr("Detached HEAD"))
        result.append((directory, branch))
    return result


def references(path):
    """Return local branches and commit tags, preserving the full namespace."""
    data = _git(path, "for-each-ref", "--sort=-version:refname",
                "--format=%(refname)%09%(objecttype)%09%(*objecttype)%09%(HEAD)",
                "refs/heads", "refs/tags")
    current, branches, tags = None, [], []
    for line in data.split("\n"):
        if not line:
            continue
        ref, kind, peeled, head = line.split("\t")
        if kind != "commit" and peeled != "commit":
            continue
        if ref.startswith("refs/heads/"):
            branches.append(ref)
            if head == "*":
                current = ref
        else:
            tags.append(ref)
    return current, branches + tags


def _commit(path, ref):
    if ref != "HEAD":
        if not ref.startswith(("refs/heads/", "refs/tags/")):
            raise ValueError(tr("Invalid Git reference"))
        _git(path, "check-ref-format", ref)
    return _git(path, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()


def switch_ref(path, ref):
    if not ref or ref == "HEAD":
        raise ValueError(tr("Invalid Git reference"))
    commit = _commit(path, ref)
    if _git(path, "status", "--porcelain", "-z", "--untracked-files=normal",
            "--ignore-submodules=none"):
        raise ValueError(tr("Commit or stash changes and untracked files, or create a worktree."))
    args = ["switch", "--no-guess", "--no-overwrite-ignore"]
    if ref.startswith("refs/tags/"):
        args.extend(["--detach", commit])
    else:
        name = ref[len("refs/heads/"):]
        if name.startswith("-") or name == "HEAD":
            raise ValueError(tr("Invalid Git branch name"))
        if any(branch == name for _, branch in worktrees(path)):
            raise ValueError(tr("Branch already open. Select its worktree instead."))
        args.extend(["--", name])
    _git(path, *args, timeout=120)


def add_tree(path, branch, directory, start="HEAD"):
    if not branch or branch.startswith("-") or branch.startswith("@{"):
        raise ValueError(tr("Enter a branch name such as feature/demo"))
    try:
        _git(path, "check-ref-format", "refs/heads/" + branch)
    except ValueError:
        raise ValueError(tr("Invalid Git branch name")) from None
    target = Path(directory)
    if not target.is_absolute() or directory.splitlines() != [directory]:
        raise ValueError(tr("Enter an absolute path without line breaks"))
    if os.path.lexists(target):
        raise ValueError(tr("Folder already exists. Choose another path."))
    if not target.parent.is_dir():
        raise ValueError(tr("Choose an existing parent folder."))
    target = target.resolve()
    if any(Path(root).resolve() in target.parents for root, _ in worktrees(path)):
        raise ValueError(tr("Choose a location outside the current working tree."))
    if _git(path, "branch", "--list", branch).strip():
        raise ValueError(tr("Branch exists. Choose another name or switch worktrees."))
    try:
        commit = _commit(path, start)
    except ValueError:
        if start != "HEAD":
            raise
        raise ValueError(tr("Create a commit before adding a worktree.")) from None
    _git(path, "worktree", "add", "-b", branch, "--", str(target), commit, timeout=120)
    return str(target)
