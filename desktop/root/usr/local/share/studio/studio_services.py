"""Local TCP listeners. Never connect to a socket to guess its protocol."""
from dataclasses import dataclass
import ipaddress
import os
import re
import subprocess


@dataclass(frozen=True)
class Listener:
    address: str
    port: int
    process: str

    def preview_url(self, scheme):
        if scheme not in ("http", "https"):
            return None
        ip = ipaddress.ip_address(self.address)
        if ip.is_unspecified:
            ip = ipaddress.ip_address("127.0.0.1" if ip.version == 4 else "::1")
        if not ip.is_loopback:
            return None
        host = str(ip) if ip.version == 4 else f"[{ip}]"
        return f"{scheme}://{host}:{self.port}"


def parse(output, version):
    for line in output.splitlines():
        fields = line.split(None, 5)
        if len(fields) < 5 or fields[0] != "LISTEN":
            continue
        host, _, port = fields[3].rpartition(":")
        host = host.split("%", 1)[0].strip("[]")
        if host == "*":
            host = "0.0.0.0" if version == 4 else "::"
        try:
            address = ipaddress.ip_address(host)
            number = int(port)
        except ValueError:
            continue
        if address.version != version or not 0 < number <= 65535:
            continue
        owners = re.findall(r'"([^"]+)",pid=(\d+)', fields[5] if len(fields) > 5 else "")
        process = ", ".join(dict.fromkeys(f"{name} ({pid})" for name, pid in owners))
        yield Listener(str(address), number, process or "Unknown process")


def listeners():
    found = []
    for version in (4, 6):
        result = subprocess.run(
            ["/usr/bin/ss", "-H", "-ltnp", f"-{version}"], timeout=3,
            capture_output=True, text=True, errors="replace", check=True,
            env=dict(os.environ, LC_ALL="C"))
        found.extend(parse(result.stdout, version))
    return sorted(found, key=lambda item: (item.port, item.address))
