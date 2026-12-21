"""Container-local resource counters. No host fallback for missing cgroup data."""
import os
from pathlib import Path
import shutil
import time
import studio_i18n as i18n


class Resources:
    last = None

    @staticmethod
    def read(file):
        return (Path("/sys/fs/cgroup") / file).read_text().strip()

    def measure(self, metric):
        try:
            return metric()
        except (ValueError, IndexError, KeyError, OSError, ZeroDivisionError):
            if metric == self.cpu:
                self.last = None
            return "Unavailable", None

    def cpu(self):
        quota, period = self.read("cpu.max").split()
        cores = len(os.sched_getaffinity(0))
        if quota != "max":
            cores = min(cores, int(quota) / int(period))
        usage = dict(line.split() for line in self.read("cpu.stat").splitlines())
        current = (time.monotonic(), int(usage["usage_usec"]), cores)
        previous, self.last = self.last, current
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
