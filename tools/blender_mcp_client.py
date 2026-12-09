"""Send Python to Blender's local MCP bridge and print its JSON response.

The bridge protocol is a null-terminated JSON request and response.  Code run
inside Blender must leave a JSON-serializable dictionary in ``result``.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9876)
    parser.add_argument("--code-file")
    args = parser.parse_args()

    if args.code_file:
        with open(args.code_file, "r", encoding="utf-8") as handle:
            code = handle.read()
    else:
        code = sys.stdin.read()

    request = json.dumps({
        "type": "execute",
        "code": code,
        "strict_json": True,
    }).encode("utf-8") + b"\0"

    chunks: list[bytes] = []
    with socket.create_connection((args.host, args.port), timeout=10.0) as conn:
        conn.settimeout(120.0)
        conn.sendall(request)
        while True:
            chunk = conn.recv(65536)
            if not chunk:
                raise RuntimeError("Blender closed the MCP connection without a response")
            if b"\0" in chunk:
                before, _sep, _after = chunk.partition(b"\0")
                chunks.append(before)
                break
            chunks.append(chunk)

    response = json.loads(b"".join(chunks).decode("utf-8"))
    print(json.dumps(response, indent=2, ensure_ascii=False))
    return 0 if response.get("status") == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
