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

    branch, oid = "", ""
    counts = dict(staged=0, changed=0, untracked=0, conflicts=0)
    for entry in result.stdout.split(b"\0"):
        if entry.startswith(b"# branch.head "):
            branch = entry[14:].decode("utf-8", "replace")
        elif entry.startswith(b"# branch.oid "):
            oid = entry[13:21].decode("ascii", "replace")
        elif entry.startswith((b"1 ", b"2 ")):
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
    return "Git · " + branch + " · " + ("  ".join(parts) or "工作区干净")
