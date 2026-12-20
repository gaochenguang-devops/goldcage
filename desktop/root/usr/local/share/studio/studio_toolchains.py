"""User-local Node.js toolchains. Only the active symlink changes on switch."""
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


def sdk_root(home=None):
    return (home or Path.home()) / ".local/share/goldcage/sdk" / (ARCH or "unsupported")


class Manager:
    def __init__(self, home=None):
        local = (home or Path.home()) / ".local"
        self.bin = local / "bin"
        base = local / "share/goldcage"
        self.legacy = base / "node" / (ARCH or "unsupported")
        self.root = sdk_root(home) / "Node.js"
        self.active = self.root / "active"

    def migrate(self):
        """Move the old versions directory once; resume after an interrupted rename."""
        old = self.legacy / "versions"
        marker = ".node-migration"
        if not ARCH or not self.legacy.is_dir():
            return
        if old.is_symlink() and old.readlink() == self.root and not (self.root / marker).exists():
            return
        if not os.path.lexists(old) and not (self.root / marker).exists():
            return
        with (self.legacy / "switch.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ToolError("Another switch is running") from exc
            resume = (self.root / marker).is_file()
            if not resume and (old.is_symlink() or os.path.lexists(self.root)):
                raise ToolError("Node directory conflict")
            source = self.root if resume else old
            legacy_active = self.legacy / "active"
            current = previous = None
            if os.path.lexists(legacy_active):
                if not legacy_active.is_symlink():
                    raise ToolError("Invalid active link")
                current, sep, previous = os.readlink(legacy_active).partition("_")
                if not sep or current not in VERSIONS or (previous and previous not in VERSIONS):
                    raise ToolError("Invalid active link")
                if not (source / current / "bin/node").is_file():
                    raise ToolError("Incomplete installation")
            links = {}
            for cmd in COMMANDS:
                link = self.bin / cmd
                target = self.active / "bin" / cmd
                if link.is_symlink() and link.readlink() == legacy_active / "bin" / cmd:
                    links[link] = target
                elif current and not os.path.lexists(link):
                    links[link] = target
                elif os.path.lexists(link) and (not link.is_symlink() or link.readlink() != target):
                    raise ToolError("Existing command conflict")
            self.bin.mkdir(parents=True, exist_ok=True)
            if not resume:
                self.root.parent.mkdir(parents=True, exist_ok=True)
                if any(os.path.lexists(old / item) for item in ("active", "lock")):
                    raise ToolError("Node directory conflict")
                (old / marker).touch()
                old.rename(self.root)
            if not os.path.lexists(old):
                old.symlink_to(self.root)
            elif not old.is_symlink() or old.readlink() != self.root:
                raise ToolError("Node directory conflict")
            if current:
                self._select(current, previous)
            with tempfile.TemporaryDirectory(dir=self.bin) as tmp:
                for link, target in links.items():
                    pending = Path(tmp) / link.name
                    pending.symlink_to(target)
                    os.replace(pending, link)
            (self.root / marker).unlink()

    def _pair(self):
        if not os.path.lexists(self.active):
            return None, None
        if not self.active.is_symlink() or os.readlink(self.active) not in VERSIONS:
            raise ToolError("Invalid active link")
        current = os.readlink(self.active)
        history = self.root / (".previous-" + current)
        previous = os.readlink(history) if history.is_symlink() else None
        if previous and previous not in VERSIONS:
            raise ToolError("Invalid active link")
        return current, previous

    def _select(self, version, previous):
        # Prepare history for the target before publishing its active link.
        history = self.root / (".previous-" + version)
        with tempfile.TemporaryDirectory(dir=self.root) as tmp:
            pending = Path(tmp) / "next"
            if previous:
                pending.symlink_to(previous)
                os.replace(pending, history)
            elif history.is_symlink():
                history.unlink()
            pending.symlink_to(version)
            os.replace(pending, self.active)

    def current(self):
        self.migrate()
        return self._pair()[0]

    def previous(self):
        self.migrate()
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
            folder.rename(self.root / version)

    def activate(self, version):
        self._change(version)

    def rollback(self):
        self._change(None)

    def deactivate(self):
        self._change(None, disable=True)

    def _change(self, requested, disable=False):
        if not ARCH:
            raise ToolError("Unsupported architecture")
        self.migrate()
        self.root.mkdir(parents=True, exist_ok=True)
        self.bin.mkdir(parents=True, exist_ok=True)
        with (self.root / "lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ToolError("Another switch is running") from exc
            current, previous = self._pair()
            if disable:
                if current:
                    self.active.unlink()
                return
            version = requested if requested is not None else previous
            if version not in VERSIONS:
                raise ToolError("No previous version")
            links = {self.bin / name: self.active / "bin" / name for name in COMMANDS}
            for link, target in links.items():
                if os.path.lexists(link) and (not link.is_symlink() or link.readlink() != target):
                    raise ToolError("Existing command conflict")
            folder = self.root / version
            if folder.exists():
                verify_install(folder, version)
            elif requested is None:
                raise ToolError("Incomplete installation")
            else:
                self._install(version)
            prior = previous if current == version else current
            created = []
            try:
                for link, target in links.items():
                    if not link.is_symlink():
                        link.symlink_to(target)
                        created.append(link)
                self._select(version, prior)
            except OSError:
                for link in created:
                    if link.is_symlink() and link.readlink() == links[link]:
                        link.unlink()
                raise


if __name__ == "__main__":
    Manager().migrate()
