"""Verified standalone runtimes. A single relative link selects each language."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from studio_toolchains import ARCH, ToolError, Manager, VERSIONS

CATALOG = json.loads(Path(__file__).with_name("sdk.json").read_text())
TOOLS = {"Node.js": VERSIONS, **CATALOG}
COMMANDS = {"Maven": ("mvn",), "Go": ("go", "gofmt"), "Python": ("python3", "pip3"), "Java": ("java", "javac")}
VARIABLES = ("GOPATH", "GOPROXY", "PIP_INDEX_URL", "JAVA_TOOL_OPTIONS")


def fetch(url, path):
    try:
        subprocess.run(["/usr/bin/curl", "-q", "-fsSL", "--proto", "=https",
                        "--proto-redir", "=https", "--connect-timeout", "15",
                        "--max-time", "600", "--retry", "1", "-o", path, url],
                       check=True, timeout=1210)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ToolError("Download failed") from exc


def verify(folder, language, version, java_home=None):
    commands = COMMANDS[language]
    if not all(os.access(folder / "bin" / name, os.X_OK) for name in commands):
        raise ToolError("Incomplete installation")
    env = {"PATH": "/usr/bin:/bin", "GOTOOLCHAIN": "local"}
    if java_home:
        env["JAVA_HOME"] = str(java_home)
    args = {"Maven": ["-v"], "Go": ["version"], "Java": ["-version"], "Python": ["-I", "--version"]}
    try:
        output = subprocess.check_output([folder / "bin" / commands[0], *args[language]],
                                         cwd="/", env=env,
                                         stderr=subprocess.STDOUT, timeout=15, text=True)
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise ToolError("Runtime verification failed") from exc
    match = re.search(r"\d+(?:\.\d+)+", output)
    if not match or match.group() != version:
        raise ToolError("Runtime verification failed")


class SDK:
    def __init__(self, home=None):
        self.node = Manager(home)
        self.base = (home or Path.home()) / ".local/share/goldcage/sdk"
        self.root = self.base / (ARCH or "unsupported")
        self.env = self.base / "environment"

    def values(self):
        if not self.env.exists():
            return {}
        return dict(line.split("=", 1) for line in self.env.read_text().splitlines()
                    if line.partition("=")[0] in VARIABLES and "=" in line)

    def save(self, values):
        lines = []
        for key, value in values.items():
            if key not in VARIABLES or (value and not value.isprintable()):
                raise ToolError("Invalid environment value")
            if key == "GOPATH" and value and not all(Path(p).is_absolute() for p in value.split(":")):
                raise ToolError("Use absolute paths for GOPATH")
            if value:
                lines.append(key + "=" + value + "\n")
        self.base.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.base) as tmp:
            path = Path(tmp) / "values"
            path.touch(mode=0o600)
            path.write_text("".join(lines))
            os.replace(path, self.env)

    def installed(self, lang, version):
        base = self.node.versions if lang == "Node.js" else self.root / lang
        return (base / version).is_dir()

    def java_home(self):
        java = self.root / "Java/active"
        if os.access(java / "bin/java", os.X_OK):
            return java
        if not os.access("/usr/bin/java", os.X_OK):
            raise ToolError("Activate Java before Maven")
        return None

    def active(self, lang):
        if lang == "Node.js":
            return self.node.current()
        link = self.root / lang / "active"
        if not link.is_symlink():
            return None
        return os.readlink(link)

    def activate(self, lang, version):
        if not ARCH:
            raise ToolError("Unsupported architecture")
        if lang == "Node.js":
            if version == "rollback":
                return self.node.rollback()
            return self.node.deactivate() if version is None else self.node.activate(version)
        if lang not in CATALOG or version is not None and version not in CATALOG[lang]:
            raise ToolError("Invalid version")
        root = self.root / lang
        root.mkdir(parents=True, exist_ok=True)
        with (root / "lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ToolError("Another switch is running") from exc
            if version is None:
                if (root / "active").is_symlink():
                    (root / "active").unlink()
                return
            java = self.java_home() if lang == "Maven" else None
            folder = root / version
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                work = Path(tmp)
                if not folder.exists():
                    if shutil.disk_usage(root).free < 1024**3:
                        raise ToolError("Not enough disk space")
                    url, digest = CATALOG[lang][version][ARCH]
                    archive = work / "sdk.tar.gz"
                    fetch(url, archive)
                    with archive.open("rb") as stream:
                        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                            raise ToolError("Checksum mismatch")
                    unpack = work / "unpack"
                    unpack.mkdir()
                    try:
                        with tarfile.open(archive, "r:gz") as tar:
                            tar.extractall(unpack, filter="data")
                    except tarfile.TarError as exc:
                        raise ToolError("Invalid archive") from exc
                    dirs = list(unpack.iterdir())
                    if len(dirs) != 1 or dirs[0].is_symlink() or not dirs[0].is_dir():
                        raise ToolError("Invalid archive")
                    verify(dirs[0], lang, version, java)
                    dirs[0].rename(folder)
                else:
                    verify(folder, lang, version, java)
                pending = work / "next"
                pending.symlink_to(version)
                os.replace(pending, root / "active")
