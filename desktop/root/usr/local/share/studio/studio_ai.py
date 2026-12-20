"""Local CLI discovery and version probes, independent of the project and user config."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile

TOOLS = {"Codex": "codex", "Claude Code": "claude"}


def search_path():
    # Never resolve a relative PATH entry inside the selected project.
    dirs = [str(Path.home() / ".local/bin"), *os.get_exec_path()]
    return os.pathsep.join(dict.fromkeys(d for d in dirs if os.path.isabs(d)))


def executable(title):
    return shutil.which(TOOLS[title], path=search_path())


def probe(title, timeout=5):
    path = executable(title)
    if not path:
        return None, "Not installed", ""
    try:
        with tempfile.TemporaryDirectory(prefix="studio-version-") as tmp:
            env = {"HOME": tmp, "CODEX_HOME": tmp, "CLAUDE_CONFIG_DIR": tmp,
                   "PATH": search_path(), "LANG": "C.UTF-8", "DISABLE_AUTOUPDATER": "1",
                   "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}
            result = subprocess.run([path, "--version"], cwd=tmp, env=env, timeout=timeout,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return path, "Version check timed out", ""
    except OSError:
        return path, "Cannot run tool", ""
    if result.returncode:
        return path, "Version check failed", str(result.returncode)
    version = re.search(rb"\b\d+\.\d+\.\d+(?:[-+][\w.-]+)?", result.stdout[:512])
    if not version:
        return path, "Unknown version", ""
    return path, "Installed", version.group().decode("ascii")
