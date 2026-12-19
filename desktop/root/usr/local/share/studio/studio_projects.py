"""Local project history and read-only Git summaries for Studio."""
from pathlib import Path
import os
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
        return "目录暂不可用"
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    try:
        result = subprocess.run(
            ["/usr/bin/git", "--no-optional-locks", "-c", "core.fsmonitor=false",
             "status", "--porcelain=v2", "--branch", "-z", "--untracked-files=normal",
             "--ignore-submodules=all"], cwd=path, env=env, capture_output=True, timeout=5)
    except subprocess.TimeoutExpired:
        return "Git 查询超时，请稍后刷新"
    except OSError:
        return "无法运行 Git，请检查安装和目录权限"
    if result.returncode:
        if b"not a git repository" in result.stderr:
            return "普通目录 · 未发现 Git 仓库"
        return "无法读取仓库，请在终端运行 git status 查看原因"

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
            tracking = "  ".join(f"{title} {int(n)}" for title, n in
                                 (("领先", ahead[1:]), ("落后", behind[1:])) if int(n))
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
        branch = "分离 HEAD " + oid
    parts = [f"{name} {counts[key]}" for key, name in
             (("conflicts", "冲突"), ("staged", "已暂存"), ("changed", "未暂存"),
              ("untracked", "未跟踪")) if counts[key]]
    status = "  ".join(parts) or "工作区干净"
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
        raise ValueError("Git 操作超时，请检查 git worktree list 后再试") from None
    if result.returncode:
        raise ValueError(result.stderr.strip()[-300:] or "Git 命令未完成")
    return result.stdout


def worktrees(path):
    result = []
    for record in _git(path, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        fields = record.split("\0")
        if not fields[0].startswith("worktree ") or "bare" in fields:
            continue
        directory = fields[0][9:]
        branch = next((v[len("branch refs/heads/"):] for v in fields
                       if v.startswith("branch refs/heads/")), "分离 HEAD")
        result.append((directory, branch))
    return result


def add_tree(path, branch, directory):
    if not branch or branch.startswith("-") or branch.startswith("@{"):
        raise ValueError("请输入新分支名，例如 feature/demo")
    try:
        _git(path, "check-ref-format", "refs/heads/" + branch)
    except ValueError:
        raise ValueError("分支名不符合 Git 规则") from None
    target = Path(directory)
    if not target.is_absolute() or directory.splitlines() != [directory]:
        raise ValueError("请输入不含换行的绝对路径")
    if os.path.lexists(target):
        raise ValueError("目录已存在，请换一个新路径")
    if not target.parent.is_dir():
        raise ValueError("请先选择已存在的父目录")
    target = target.resolve()
    if any(Path(root).resolve() in target.parents for root, _ in worktrees(path)):
        raise ValueError("请选择当前仓库工作目录以外的位置")
    if _git(path, "branch", "--list", branch).strip():
        raise ValueError("分支已存在，请选择其他名称或切换已有工作树")
    try:
        commit = _git(path, "rev-parse", "--verify", "HEAD^{commit}").strip()
    except ValueError:
        raise ValueError("当前仓库还没有可用提交，请先提交一次") from None
    _git(path, "worktree", "add", "-b", branch, "--", str(target), commit, timeout=120)
    return str(target)
