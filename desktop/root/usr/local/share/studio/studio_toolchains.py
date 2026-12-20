"""User-local Node.js toolchains. Only the active symlink changes on switch."""
import sys
import re
import fcntl
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tarfile
import tempfile

ARCH = {"x86_64": "x64", "aarch64": "arm64"}.get(platform.machine())
COMMANDS = ("node", "npm", "npx")
# Pinned from https://nodejs.org/dist/v<VERSION>/SHASUMS256.txt
VERSIONS = {
    "24.24.0": {
        "x64": "e18f625c59096773a08eabc889e41a9b44a265478ca3ad36441b66f8216dde17",
        "arm64": "1d72b6c0f94bed300f455af7a57c373b1b899cf6768c51176b336a200db5de31",
    },
    "22.24.0": {
        "x64": "d97f6cf3dcda8aac8401ffc168b0e6b6debb387a10816752e40e4bc88de33fa2",
        "arm64": "2c80687029b236cb3db838be270e061391b6cee0bf32ac9aa303a3f15c405152",
    },
}


class ToolError(Exception):
    pass


def package(version):
    return f"node-v{version}-linux-{ARCH}"


def download(version, dest):
    url = f"https://nodejs.org/dist/v{version}/{package(version)}.tar.xz"
    try:
        subprocess.run(["/usr/bin/curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                        "--connect-timeout", "12", "--max-time", "180", "--retry", "1",
                        "--output", str(dest), url], check=True, timeout=380)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ToolError("Download failed") from exc


def verify_install(folder, version):
    if not all(os.access(folder / "bin" / name, os.X_OK) for name in COMMANDS):
        raise ToolError("Incomplete installation")
    try:
        actual = subprocess.check_output([folder / "bin/node", "--version"], cwd=folder,
                                         env={"PATH": "/usr/bin:/bin"}, timeout=8)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ToolError("Node verification failed") from exc
    if actual.strip() != ("v" + version).encode():
        raise ToolError("Node verification failed")


class Manager:
    def __init__(self, home=None):
        local = (home or Path.home()) / ".local"
        self.bin = local / "bin"
        self.root = local / "share/goldcage/node" / (ARCH or "unsupported")
        self.versions = self.root / "versions"
        self.active = self.root / "active"

    def _pair(self):
        try:
            target = os.readlink(self.active)
        except FileNotFoundError:
            return None, None
        except OSError as exc:
            raise ToolError("Invalid active link") from exc
        current, _, previous = Path(target).name.partition("_")
        if current not in VERSIONS or (previous and previous not in VERSIONS) or target != f"{current}_{previous}":
            raise ToolError("Invalid active link")
        return current, previous or None

    def current(self):
        return self._pair()[0]

    def previous(self):
        return self._pair()[1]

    def _install(self, version):
        if shutil.disk_usage(self.root).free < 350 * 1024**2:
            raise ToolError("Not enough disk space")
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            work = Path(tmp)
            archive = work / "node.tar.xz"
            download(version, archive)
            with archive.open("rb") as fp:
                if hashlib.file_digest(fp, "sha256").hexdigest() != VERSIONS[version][ARCH]:
                    raise ToolError("Checksum mismatch")
            try:
                with tarfile.open(archive, "r:xz") as tar:
                    tar.extractall(work, filter="data")
            except tarfile.TarError as exc:
                raise ToolError("Invalid archive") from exc
            folder = work / package(version)
            verify_install(folder, version)
            folder.rename(self.versions / version)

    def activate(self, version):
        self._change(version)

    def rollback(self):
        self._change(None)

    def _change(self, requested):
        if not ARCH:
            raise ToolError("Unsupported architecture")
        self.versions.mkdir(parents=True, exist_ok=True)
        self.bin.mkdir(parents=True, exist_ok=True)
        with (self.root / "switch.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ToolError("Another switch is running") from exc
            current, previous = self._pair()
            version = requested if requested is not None else previous
            if version not in VERSIONS:
                raise ToolError("No previous version")
            links = {self.bin / name: self.active / "bin" / name for name in COMMANDS}
            for link, target in links.items():
                if os.path.lexists(link) and (not link.is_symlink() or link.readlink() != target):
                    raise ToolError("Existing command conflict")
            folder = self.versions / version
            if folder.exists():
                verify_install(folder, version)
            elif requested is None:
                raise ToolError("Incomplete installation")
            else:
                self._install(version)
            # Each immutable alias encodes both versions. One rename commits the
            # entire command set and rollback history, even after interruption.
            prior = previous if current == version else current
            alias = self.root / f"{version}_{prior or ''}"
            if not os.path.lexists(alias):
                alias.symlink_to(folder)
            if not alias.is_symlink() or alias.readlink() != folder:
                raise ToolError("Invalid active link")
            created = []
            try:
                for link, target in links.items():
                    if not link.is_symlink():
                        link.symlink_to(target)
                        created.append(link)
                with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                    pending = Path(tmp) / "active"
                    pending.symlink_to(alias.name)
                    os.replace(pending, self.active)
            except OSError:
                for link in created:
                    if link.is_symlink() and link.readlink() == links[link]:
                        link.unlink()
                raise


# Debian tools are separate from the user-managed Node.js versions.
SYSTEM = {
    "Go (Golang)": (("go", "gofmt"), ("golang-go",)),
    "Python 3": (("python3", "pip3", "venv"), ("python3", "python3-pip", "python3-venv")),
    "Java JDK": (("java", "javac"), ("default-jdk-headless",)),
    "Maven": (("mvn",), ("maven",)),
}


def system_status(name, root=Path("/usr")):
    commands, _ = SYSTEM[name]
    missing = []
    for command in commands:
        if command == "venv":
            available = (root / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}"
                         / "ensurepip/__init__.py").is_file()
        else:
            available = os.access(root / "bin" / command, os.X_OK)
        if not available:
            missing.append(command)
    primary = commands[0]
    version = ""
    if primary not in missing:
        args = {"go": ["version"], "python3": ["-I", "--version"],
                "java": ["-version"], "mvn": ["-v"]}[primary]
        try:
            output = subprocess.check_output(
                [root / "bin" / primary, *args], stderr=subprocess.STDOUT,
                cwd="/", env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()),
                              "LANG": "C", "GOTOOLCHAIN": "local"}, timeout=6, text=True)
            match = re.search(r"\d+(?:\.\d+)+", output)
            version = match.group() if match else ""
        except (OSError, subprocess.SubprocessError, UnicodeError):
            missing.append(primary)
    return version, missing


def install_system(name, zh):
    packages = SYSTEM[name][1]
    print(("安装到当前容器，重建后需重装" if zh else
           "Install in this container. Reinstall after rebuilding.") + "\n" + " ".join(packages))
    if input("确认安装？[y/N] " if zh else "Install? [y/N] ").strip().lower() != "y":
        return
    apt = ["/usr/bin/sudo", "/usr/bin/apt-get", "-o", "Dir::Etc::sourceparts=-",
           "-o", "Acquire::Languages=none", "-o", "Acquire::IndexTargets::deb-src::Sources::DefaultEnabled=false"]
    try:
        subprocess.run([*apt, "update", "--error-on=any"], check=True)
        subprocess.run([*apt, "install", "--no-install-recommends", *packages], check=True)
        if system_status(name)[1]:
            raise ToolError("Incomplete installation")
        print("安装完成，请刷新工具链" if zh else "Installed. Refresh Toolchains.")
    except (OSError, subprocess.SubprocessError, ToolError) as exc:
        print("安装未完成" if zh else "Installation failed", exc)
    input("按回车关闭" if zh else "Press Enter to close")


if __name__ == "__main__":
    install_system(sys.argv[1], sys.argv[2] == "zh")
