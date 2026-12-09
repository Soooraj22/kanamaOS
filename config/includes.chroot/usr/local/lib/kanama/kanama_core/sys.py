"""Timeout-guarded subprocess execution and binary discovery for Kanama OS."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

DEFAULT_EXTRA_BIN_PATHS = (
    "/usr/local/sbin",
    "/usr/local/bin",
    "/usr/sbin",
    "/sbin",
    "/usr/bin",
    "/bin",
)


@dataclass(frozen=True)
class CommandResult:
    """Structured result from running an external command."""

    cmd: list[str]
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False
    elapsed_ms: float = 0.0

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    @property
    def output(self) -> str:
        return (self.stdout or self.stderr).strip()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["ok"] = self.ok
        return data


def which_any(
    *names: str,
    extra_paths: Sequence[str] = DEFAULT_EXTRA_BIN_PATHS,
) -> str | None:
    """Find the first available executable among candidate names."""
    for name in names:
        if not name:
            continue
        found = shutil.which(name)
        if found:
            return found
        if os.name == "posix":
            for directory in extra_paths:
                candidate = Path(directory) / name
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return str(candidate)
    return None


def _decode_output(data: str | bytes | None) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return data


def run_cmd(
    cmd: Sequence[str],
    *,
    timeout: float = 15.0,
    cwd: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    input_text: str | None = None,
) -> CommandResult:
    """Run a command with timeout guard and structured CommandResult."""
    cmd_list = [str(part) for part in cmd]
    if not cmd_list:
        return CommandResult(
            cmd=[],
            returncode=2,
            stdout="",
            stderr="empty command",
            timed_out=False,
            elapsed_ms=0.0,
        )

    merged_env: dict[str, str] | None = None
    if env is not None:
        merged_env = os.environ.copy()
        merged_env.update({str(k): str(v) for k, v in env.items()})

    started = time.monotonic()
    try:
        proc = subprocess.run(
            cmd_list,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=str(cwd) if cwd is not None else None,
            env=merged_env,
            input=input_text,
            check=False,
        )
        elapsed_ms = round((time.monotonic() - started) * 1000.0, 2)
        return CommandResult(
            cmd=cmd_list,
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
            timed_out=False,
            elapsed_ms=elapsed_ms,
        )
    except FileNotFoundError:
        elapsed_ms = round((time.monotonic() - started) * 1000.0, 2)
        return CommandResult(
            cmd=cmd_list,
            returncode=127,
            stdout="",
            stderr=f"command not found: {cmd_list[0]}",
            timed_out=False,
            elapsed_ms=elapsed_ms,
        )
    except subprocess.TimeoutExpired as exc:
        elapsed_ms = round((time.monotonic() - started) * 1000.0, 2)
        return CommandResult(
            cmd=cmd_list,
            returncode=124,
            stdout=_decode_output(exc.stdout),
            stderr=_decode_output(exc.stderr) or f"command timed out after {timeout}s",
            timed_out=True,
            elapsed_ms=elapsed_ms,
        )


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_wayland() -> bool:
    return os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland" or bool(
        os.environ.get("WAYLAND_DISPLAY")
    )


def has_systemd() -> bool:
    return is_linux() and Path("/run/systemd/system").is_dir()
