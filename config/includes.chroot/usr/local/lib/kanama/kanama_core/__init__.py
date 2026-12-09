"""Kanama OS Core SDK."""

from __future__ import annotations

from .config import (
    KanamaConfig,
    ensure_dir,
    load_json,
    save_json_atomic,
    system_config_dir,
    user_cache_dir,
    user_config_dir,
    user_data_dir,
)
from .ipc import daemon_request, default_socket_path, is_daemon_running
from .polkit import (
    build_privileged_cmd,
    check_authorized,
    has_pkexec,
    is_root,
    run_privileged,
)
from .sys import (
    CommandResult,
    has_systemd,
    is_linux,
    is_wayland,
    run_cmd,
    which_any,
)
from .telemetry import (
    collect_snapshot,
    compute_cpu_usage,
    read_battery_info,
    read_cpu_stat,
    read_disk_io,
    read_disk_usage,
    read_gpu_info,
    read_loadavg,
    read_memory_info,
    read_net_io,
    read_thermals,
    read_top_processes,
)

__title__ = "Kanama OS Core SDK"

__all__ = [
    "CommandResult",
    "KanamaConfig",
    "build_privileged_cmd",
    "check_authorized",
    "collect_snapshot",
    "compute_cpu_usage",
    "daemon_request",
    "default_socket_path",
    "ensure_dir",
    "has_pkexec",
    "has_systemd",
    "is_daemon_running",
    "is_linux",
    "is_root",
    "is_wayland",
    "load_json",
    "read_battery_info",
    "read_cpu_stat",
    "read_disk_io",
    "read_disk_usage",
    "read_gpu_info",
    "read_loadavg",
    "read_memory_info",
    "read_net_io",
    "read_thermals",
    "read_top_processes",
    "run_cmd",
    "run_privileged",
    "save_json_atomic",
    "system_config_dir",
    "user_cache_dir",
    "user_config_dir",
    "user_data_dir",
    "which_any",
]
