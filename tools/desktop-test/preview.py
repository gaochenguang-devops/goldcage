"""Check a GoldCage preview through its published HTTP port, ignoring proxies."""
import argparse
import base64
from contextlib import closing
import hashlib
from http.client import HTTPConnection, HTTPException
import os
import sys


def check(host, port):
    authority = f"127.0.0.1:{port}"
    with closing(HTTPConnection(host, port, timeout=5)) as conn:
        conn.request("GET", "/", headers={"Host": authority})
        response = conn.getresponse()
        if response.status != 200 or b"selkies-core.js" not in response.read(1024 * 1024):
            raise ValueError(f"HTTP {response.status}，未找到 Selkies 桌面页面")
    print("PASS Selkies HTTP 200")
    key = base64.b64encode(os.urandom(16)).decode()
    magic = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
    expected = base64.b64encode(hashlib.sha1((key + magic).encode()).digest()).decode()
    with closing(HTTPConnection(host, port, timeout=5)) as conn:
        conn.request("GET", "/api/websockets", headers={
            "Host": authority, "Origin": f"http://{authority}", "Connection": "Upgrade",
            "Upgrade": "websocket", "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": key})
        response = conn.getresponse()
        if (response.status != 101 or response.getheader("Upgrade", "").lower() != "websocket"
                or response.getheader("Sec-WebSocket-Accept") != expected):
            raise ValueError(f"WebSocket 握手失败，HTTP {response.status}")
    print("PASS Selkies WebSocket 101")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", choices=("127.0.0.1", "host.docker.internal"), default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3100)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("端口应在 1–65535 之间")
    try:
        check(args.host, args.port)
    except (HTTPException, OSError, ValueError) as exc:
        sys.exit(f"入口检查失败：{exc}。请核对端口映射，并在目标桌面运行 gc doctor。")
