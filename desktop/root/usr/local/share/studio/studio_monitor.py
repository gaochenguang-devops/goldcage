"""Container-local resource counters. No host fallback for missing cgroup data."""
import os
from pathlib import Path
import shutil
import time
import studio_i18n as i18n


class Resources:
    last = None
    cores = None

    @staticmethod
    def read(file):
        return (Path("/sys/fs/cgroup") / file).read_text().strip()

    def measure(self, metric):
        try:
            return metric()
        except (ValueError, IndexError, KeyError, OSError, ZeroDivisionError):
            if metric == self.cpu:
                self.last = self.cores = None
            return "Unavailable", None

    def cpu(self):
        quota, period = self.read("cpu.max").split()
        cores = len(os.sched_getaffinity(0))
        if quota != "max":
            cores = min(cores, int(quota) / int(period))
        usage = dict(line.split() for line in self.read("cpu.stat").splitlines())
        current = (time.monotonic(), int(usage["usage_usec"]), cores)
        previous, self.last = self.last, current
        self.cores = cores
        if not previous or previous[2] != cores or current[1] < previous[1]:
            return "Sampling", None
        load = (current[1] - previous[1]) / ((current[0] - previous[0]) * 1e6 * cores)
        return f"{min(load, 1):.1%}", load

    def memory(self):
        used = int(self.read("memory.current"))
        limit = self.read("memory.max")
        if limit == "max":
            return f"{used / 2**30:.1f} GiB", None
        return f"{used / 2**30:.1f} / {int(limit) / 2**30:g} GiB", used / int(limit)

    def disk(self):
        total, used, free = shutil.disk_usage(Path.home())
        text = f"可用 {free / 2**30:.1f} GiB" if i18n.language == "zh" else f"{free / 2**30:.1f} GiB free"
        return text, used / total


def parse_stat(line):
    # comm may contain spaces, newlines or ')' so split at the final closing parenthesis.
    prefix, _, rest = line.rpartition(")")
    pid, _, name = prefix.partition("(")
    fields = rest.split()
    key = int(pid), int(fields[19])
    return key, " ".join(name.split()), int(fields[11]) + int(fields[12]), int(fields[21])


def processes(previous, cores):
    now = time.monotonic()
    before, capacity, old = previous or (now, None, {})
    scale = (now - before) * os.sysconf("SC_CLK_TCK") * cores if capacity == cores and cores else 0
    page = os.sysconf("SC_PAGE_SIZE")
    counters, rows = {}, []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            key, name, ticks, pages = parse_stat((entry / "stat").read_text(errors="replace"))
        except (OSError, ValueError, IndexError):
            continue  # Exited or not accessible to this user.
        counters[key] = ticks
        load = None
        if scale > 0 and key in old and ticks >= old[key]:
            load = min(1, (ticks - old[key]) / scale)
        rows.append((key[0], name, load, pages * page / 2**20))
    return (now, cores, counters), rows
