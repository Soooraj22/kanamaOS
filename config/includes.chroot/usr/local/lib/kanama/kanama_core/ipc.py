"""Lightweight JSON-over-socket IPC client for kanama-daemon."""

from __future__ import annotations

import json
import os
import socket
from pathlib import Path
from typing import Any

from .config import user_cache_dir


def default_socket_path() -> Path:
    """Return the default kanama-daemon Unix socket path."""
    override = os.environ.get("KANAMA_DAEMON_SOCK", "").strip()
    if override:
        return Path(override)
    return user_cache_dir() / "daemon.sock"


def _connect_socket(target: str | Path, timeout: float) -> socket.socket:
    target_str = str(target)
    if target_str.startswith("tcp://"):
        host_port = target_str[len("tcp://") :]
        host, port_str = host_port.rsplit(":", 1)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.settimeout(timeout)
            sock.connect((host, int(port_str)))
            return sock
        except BaseException:
            sock.close()
            raise

    af_unix = getattr(socket, "AF_UNIX", None)
    if af_unix is None:
        raise OSError("AF_UNIX sockets are not supported on this platform")
    sock = socket.socket(af_unix, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(target_str)
        return sock
    except BaseException:
        sock.close()
        raise


def daemon_request(
    method: str,
    params: dict[str, Any] | None = None,
    *,
    timeout: float = 1.5,
    socket_path: str | Path | None = None,
) -> dict[str, Any]:
    """Send a single JSON-line RPC request to kanama-daemon and return the parsed response."""
    target = socket_path if socket_path is not None else default_socket_path()
    payload = json.dumps({"method": method, "params": params or {}}, ensure_ascii=False) + "\n"
    try:
        with _connect_socket(target, timeout=timeout) as sock:
            sock.sendall(payload.encode("utf-8"))
            chunks: list[bytes] = []
            while True:
                data = sock.recv(65536)
                if not data:
                    break
                chunks.append(data)
                if b"\n" in data:
                    break
            raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
            if not raw:
                return {"ok": False, "error": "empty_response"}
            first_line = raw.splitlines()[0]
            parsed = json.loads(first_line)
            if isinstance(parsed, dict):
                return parsed
            return {"ok": False, "error": "invalid_response_type"}
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"ok": False, "error": "daemon_offline", "detail": str(exc)}


def is_daemon_running(socket_path: str | Path | None = None, *, timeout: float = 0.5) -> bool:
    """Return True if kanama-daemon responds to ping."""
    res = daemon_request("ping", timeout=timeout, socket_path=socket_path)
    return bool(res.get("ok"))
