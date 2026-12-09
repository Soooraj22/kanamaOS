"""PolicyKit (pkexec) privilege elevation helpers for Kanama OS."""

from __future__ import annotations

import os
from typing import Mapping, Sequence

from .sys import CommandResult, run_cmd, which_any


def is_root() -> bool:
    """Return True if running with effective UID 0 on POSIX."""
    geteuid = getattr(os, "geteuid", None)
    if geteuid is None:
        return False
    return geteuid() == 0


def has_pkexec() -> bool:
    """Return True if pkexec is available on the system."""
    return which_any("pkexec") is not None


def build_privileged_cmd(
    cmd: Sequence[str],
    *,
    use_pkexec: bool = True,
) -> list[str]:
    """Wrap a command with pkexec (preferred) or sudo when not already root."""
    cmd_list = [str(part) for part in cmd]
    if not cmd_list or is_root():
        return cmd_list

    if use_pkexec:
        pkexec = which_any("pkexec")
        if pkexec:
            return [pkexec, *cmd_list]

    sudo = which_any("sudo")
    if sudo:
        return [sudo, "-n", *cmd_list]

    return cmd_list


def run_privileged(
    cmd: Sequence[str],
    *,
    timeout: float = 30.0,
    use_pkexec: bool = True,
    env: Mapping[str, str] | None = None,
) -> CommandResult:
    """Execute a command with native PolicyKit GUI elevation when needed."""
    wrapped = build_privileged_cmd(cmd, use_pkexec=use_pkexec)
    return run_cmd(wrapped, timeout=timeout, env=env)


def check_authorized(action_id: str) -> bool:
    """Non-interactively check if the current process is authorized for a PolicyKit action."""
    if is_root():
        return True
    pkcheck = which_any("pkcheck")
    if not pkcheck:
        return False
    res = run_cmd(
        [pkcheck, "--action-id", action_id, "--process", str(os.getpid())],
        timeout=5.0,
    )
    return res.ok
