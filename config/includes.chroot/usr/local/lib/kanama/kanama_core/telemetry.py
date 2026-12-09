"""Fast /proc and /sys telemetry readers for Kanama OS."""

from __future__ import annotations

import os
import re
import shutil
import time
from pathlib import Path
from typing import Any

from .sys import run_cmd, which_any

_PHYSICAL_DISK_RE = re.compile(r"^(sd[a-z]+|nvme\d+n\d+|vd[a-z]+|mmcblk\d+)$")


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None


def _read_int(path: Path) -> int | None:
    raw = _read_text(path)
    if raw is None:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def read_cpu_stat(proc_root: Path = Path("/proc")) -> dict[str, tuple[int, int]]:
    """Read cumulative CPU jiffies (active, total) per core and overall from /proc/stat."""
    raw = _read_text(proc_root / "stat")
    if not raw:
        return {}
    result: dict[str, tuple[int, int]] = {}
    for line in raw.splitlines():
        if not line.startswith("cpu"):
            continue
        parts = line.split()
        if len(parts) < 5:
            continue
        label = parts[0]
        try:
            values = [int(x) for x in parts[1:]]
        except ValueError:
            continue
        idle = values[3] + (values[4] if len(values) > 4 else 0)
        total = sum(values)
        active = max(0, total - idle)
        result[label] = (active, total)
    return result


def compute_cpu_usage(
    prev: dict[str, tuple[int, int]],
    curr: dict[str, tuple[int, int]],
) -> dict[str, float]:
    """Compute CPU utilization percentages between two read_cpu_stat samples."""
    usage: dict[str, float] = {}
    for key, (curr_active, curr_total) in curr.items():
        if key not in prev:
            continue
        prev_active, prev_total = prev[key]
        d_total = curr_total - prev_total
        d_active = curr_active - prev_active
        if d_total <= 0:
            usage[key] = 0.0
        else:
            pct = (d_active / d_total) * 100.0
            usage[key] = round(max(0.0, min(100.0, pct)), 1)
    return usage


def read_loadavg(proc_root: Path = Path("/proc")) -> tuple[float, float, float]:
    """Read 1m, 5m, 15m load averages from /proc/loadavg."""
    raw = _read_text(proc_root / "loadavg")
    if not raw:
        return (0.0, 0.0, 0.0)
    parts = raw.split()
    try:
        return (float(parts[0]), float(parts[1]), float(parts[2]))
    except (IndexError, ValueError):
        return (0.0, 0.0, 0.0)


def read_memory_info(
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys"),
) -> dict[str, Any]:
    """Read RAM, swap, and ZRAM statistics from /proc/meminfo and /sys/block/zram*."""
    raw = _read_text(proc_root / "meminfo")
    kb: dict[str, int] = {}
    if raw:
        for line in raw.splitlines():
            if ":" not in line:
                continue
            key, rest = line.split(":", 1)
            tokens = rest.strip().split()
            if tokens:
                try:
                    kb[key.strip()] = int(tokens[0])
                except ValueError:
                    pass

    total_kb = kb.get("MemTotal", 0)
    avail_kb = kb.get("MemAvailable", kb.get("MemFree", 0))
    used_kb = max(0, total_kb - avail_kb)
    swap_total_kb = kb.get("SwapTotal", 0)
    swap_free_kb = kb.get("SwapFree", 0)
    swap_used_kb = max(0, swap_total_kb - swap_free_kb)

    zram_orig = 0
    zram_compr = 0
    zram_mem = 0
    block_dir = sys_root / "block"
    if block_dir.is_dir():
        for dev in sorted(block_dir.glob("zram*")):
            mm_stat = _read_text(dev / "mm_stat")
            if mm_stat:
                cols = mm_stat.split()
                if len(cols) >= 3:
                    try:
                        zram_orig += int(cols[0])
                        zram_compr += int(cols[1])
                        zram_mem += int(cols[2])
                    except ValueError:
                        pass

    total_mb = round(total_kb / 1024.0, 1)
    used_mb = round(used_kb / 1024.0, 1)
    avail_mb = round(avail_kb / 1024.0, 1)
    pct = round((used_kb / total_kb) * 100.0, 1) if total_kb > 0 else 0.0
    zram_ratio = round(zram_orig / zram_compr, 2) if zram_compr > 0 else 0.0

    return {
        "total_mb": total_mb,
        "used_mb": used_mb,
        "available_mb": avail_mb,
        "percent": pct,
        "swap_total_mb": round(swap_total_kb / 1024.0, 1),
        "swap_used_mb": round(swap_used_kb / 1024.0, 1),
        "zram_orig_mb": round(zram_orig / (1024.0 * 1024.0), 1),
        "zram_compr_mb": round(zram_compr / (1024.0 * 1024.0), 1),
        "zram_mem_mb": round(zram_mem / (1024.0 * 1024.0), 1),
        "zram_ratio": zram_ratio,
    }


def read_gpu_info(sys_root: Path = Path("/sys"), *, query_nvidia: bool = True) -> list[dict[str, Any]]:
    """Inspect GPUs via nvidia-smi (if present) and /sys/class/drm/card*."""
    gpus: list[dict[str, Any]] = []
    if query_nvidia:
        nvidia_smi = which_any("nvidia-smi")
        if nvidia_smi:
            res = run_cmd(
                [
                    nvidia_smi,
                    "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                    "--format=csv,noheader,nounits",
                ],
                timeout=3.0,
            )
            if res.ok and res.stdout.strip():
                for idx, line in enumerate(res.stdout.strip().splitlines()):
                    cols = [c.strip() for c in line.split(",")]
                    if len(cols) >= 5:
                        try:
                            gpus.append(
                                {
                                    "id": f"nvidia-{idx}",
                                    "vendor": "nvidia",
                                    "name": cols[0],
                                    "busy_percent": float(cols[1]),
                                    "vram_used_mb": float(cols[2]),
                                    "vram_total_mb": float(cols[3]),
                                    "temp_c": float(cols[4]),
                                }
                            )
                        except ValueError:
                            pass

    drm_dir = sys_root / "class" / "drm"
    if drm_dir.is_dir():
        for card in sorted(drm_dir.glob("card[0-9]*")):
            if "-" in card.name:
                continue
            dev_dir = card / "device"
            if not dev_dir.is_dir():
                continue
            vendor = (_read_text(dev_dir / "vendor") or "").lower()
            if vendor == "0x10de" and any(g.get("vendor") == "nvidia" for g in gpus):
                continue
            busy = _read_int(dev_dir / "gpu_busy_percent")
            vram_total = _read_int(dev_dir / "mem_info_vram_total")
            vram_used = _read_int(dev_dir / "mem_info_vram_used")
            vendor_name = {"0x1002": "amd", "0x8086": "intel", "0x10de": "nvidia"}.get(
                vendor, vendor or "unknown"
            )
            gpus.append(
                {
                    "id": card.name,
                    "vendor": vendor_name,
                    "name": f"{vendor_name.upper()} DRM ({card.name})",
                    "busy_percent": float(busy) if busy is not None else None,
                    "vram_used_mb": round(vram_used / (1024.0 * 1024.0), 1)
                    if vram_used is not None
                    else None,
                    "vram_total_mb": round(vram_total / (1024.0 * 1024.0), 1)
                    if vram_total is not None
                    else None,
                    "temp_c": None,
                }
            )
    return gpus


def read_disk_io(proc_root: Path = Path("/proc")) -> dict[str, dict[str, int]]:
    """Read cumulative read/write bytes for physical block devices from /proc/diskstats."""
    raw = _read_text(proc_root / "diskstats")
    if not raw:
        return {}
    stats: dict[str, dict[str, int]] = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) < 14:
            continue
        dev = parts[2]
        if not _PHYSICAL_DISK_RE.match(dev):
            continue
        try:
            sectors_read = int(parts[5])
            sectors_written = int(parts[9])
        except ValueError:
            continue
        stats[dev] = {
            "sectors_read": sectors_read,
            "sectors_written": sectors_written,
            "read_bytes": sectors_read * 512,
            "write_bytes": sectors_written * 512,
        }
    return stats


def read_disk_usage(path: str | Path = "/") -> dict[str, Any]:
    """Return disk space usage in GB and percent for a mount path."""
    try:
        du = shutil.disk_usage(str(path))
    except OSError:
        return {"total_gb": 0.0, "used_gb": 0.0, "free_gb": 0.0, "percent": 0.0}
    gb = 1024.0 ** 3
    pct = round((du.used / du.total) * 100.0, 1) if du.total > 0 else 0.0
    return {
        "total_gb": round(du.total / gb, 2),
        "used_gb": round(du.used / gb, 2),
        "free_gb": round(du.free / gb, 2),
        "percent": pct,
    }


def read_net_io(proc_root: Path = Path("/proc")) -> dict[str, dict[str, int]]:
    """Read cumulative RX/TX bytes and packets per non-loopback interface from /proc/net/dev."""
    raw = _read_text(proc_root / "net" / "dev")
    if not raw:
        return {}
    result: dict[str, dict[str, int]] = {}
    for line in raw.splitlines()[2:]:
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        iface = iface.strip()
        if not iface or iface == "lo":
            continue
        cols = rest.split()
        if len(cols) < 10:
            continue
        try:
            result[iface] = {
                "rx_bytes": int(cols[0]),
                "rx_packets": int(cols[1]),
                "tx_bytes": int(cols[8]),
                "tx_packets": int(cols[9]),
            }
        except ValueError:
            continue
    return result


def read_battery_info(sys_root: Path = Path("/sys")) -> list[dict[str, Any]]:
    """Read battery status, capacity, health, cycle count, and charge threshold."""
    ps_dir = sys_root / "class" / "power_supply"
    if not ps_dir.is_dir():
        return []
    batteries: list[dict[str, Any]] = []
    for bat in sorted(ps_dir.glob("BAT*")):
        if not bat.is_dir():
            continue
        status = _read_text(bat / "status") or "Unknown"
        capacity = _read_int(bat / "capacity")
        cycle_count = _read_int(bat / "cycle_count")
        full = _read_int(bat / "energy_full") or _read_int(bat / "charge_full")
        design = _read_int(bat / "energy_full_design") or _read_int(bat / "charge_full_design")
        health_pct = (
            round(min(100.0, (full / design) * 100.0), 1)
            if full and design and design > 0
            else None
        )
        power_uw = _read_int(bat / "power_now")
        limit = _read_int(bat / "charge_control_end_threshold")
        batteries.append(
            {
                "name": bat.name,
                "status": status,
                "capacity_percent": capacity,
                "cycle_count": cycle_count,
                "health_percent": health_pct,
                "power_watts": round(power_uw / 1_000_000.0, 2) if power_uw is not None else None,
                "charge_limit_percent": limit,
            }
        )
    return batteries


def read_thermals(sys_root: Path = Path("/sys")) -> list[dict[str, Any]]:
    """Read thermal zone temperatures in Celsius from /sys/class/thermal/thermal_zone*."""
    th_dir = sys_root / "class" / "thermal"
    if not th_dir.is_dir():
        return []
    zones: list[dict[str, Any]] = []
    for zone in sorted(th_dir.glob("thermal_zone*")):
        if not zone.is_dir():
            continue
        temp_milli = _read_int(zone / "temp")
        if temp_milli is None:
            continue
        zone_type = _read_text(zone / "type") or zone.name
        zones.append(
            {
                "zone": zone.name,
                "type": zone_type,
                "temp_c": round(temp_milli / 1000.0, 1),
            }
        )
    return zones


def read_top_processes(
    limit: int = 10,
    proc_root: Path = Path("/proc"),
) -> list[dict[str, Any]]:
    """Return top processes sorted by resident memory (RSS) using /proc/<pid>/*."""
    if not proc_root.is_dir():
        return []
    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
    except (AttributeError, ValueError, OSError):
        page_size = 4096

    procs: list[dict[str, Any]] = []
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        stat_raw = _read_text(entry / "stat")
        if not stat_raw:
            continue
        rparen = stat_raw.rfind(")")
        lparen = stat_raw.find("(")
        if lparen < 0 or rparen <= lparen:
            continue
        comm = stat_raw[lparen + 1 : rparen]
        rest = stat_raw[rparen + 2 :].split()
        if len(rest) < 22:
            continue
        try:
            state = rest[0]
            utime = int(rest[11])
            stime = int(rest[12])
            rss_pages = int(rest[21])
        except ValueError:
            continue
        rss_mb = round((rss_pages * page_size) / (1024.0 * 1024.0), 2)
        procs.append(
            {
                "pid": pid,
                "name": comm,
                "state": state,
                "rss_mb": rss_mb,
                "cpu_ticks": utime + stime,
            }
        )

    procs.sort(key=lambda p: (p["rss_mb"], p["cpu_ticks"]), reverse=True)
    return procs[: max(0, limit)]


def collect_snapshot(
    *,
    prev_cpu: dict[str, tuple[int, int]] | None = None,
    proc_root: Path = Path("/proc"),
    sys_root: Path = Path("/sys"),
    top_n: int = 10,
) -> dict[str, Any]:
    """Collect a unified system telemetry snapshot."""
    curr_cpu = read_cpu_stat(proc_root)
    cpu_usage = compute_cpu_usage(prev_cpu, curr_cpu) if prev_cpu else {}
    return {
        "timestamp": round(time.time(), 3),
        "cpu_raw": curr_cpu,
        "cpu_percent": cpu_usage,
        "loadavg": read_loadavg(proc_root),
        "memory": read_memory_info(proc_root, sys_root),
        "gpus": read_gpu_info(sys_root),
        "disk_io": read_disk_io(proc_root),
        "disk_usage": read_disk_usage("/"),
        "network": read_net_io(proc_root),
        "batteries": read_battery_info(sys_root),
        "thermals": read_thermals(sys_root),
        "top_processes": read_top_processes(limit=top_n, proc_root=proc_root),
    }
