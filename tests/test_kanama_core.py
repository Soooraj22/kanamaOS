"""Unit tests for Kanama OS Core SDK (kanama_core)."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "config" / "includes.chroot" / "usr" / "local" / "lib" / "kanama"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

import kanama_core  # noqa: E402
import xml.etree.ElementTree as ET
from kanama_core import (  # noqa: E402
    CommandResult,
    KanamaConfig,
    build_privileged_cmd,
    check_authorized,
    collect_snapshot,
    compute_cpu_usage,
    is_root,
    load_json,
    read_battery_info,
    read_cpu_stat,
    read_disk_io,
    read_gpu_info,
    read_memory_info,
    read_net_io,
    read_thermals,
    read_top_processes,
    run_cmd,
    run_privileged,
    save_json_atomic,
    system_config_dir,
    user_cache_dir,
    user_config_dir,
    user_data_dir,
    which_any,
)


class KanamaCoreConfigTests(unittest.TestCase):
    def test_xdg_and_system_dirs_respect_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {
                "XDG_CONFIG_HOME": str(Path(tmp) / "cfg"),
                "XDG_CACHE_HOME": str(Path(tmp) / "cache"),
                "XDG_DATA_HOME": str(Path(tmp) / "data"),
                "KANAMA_ETC_DIR": str(Path(tmp) / "etc"),
            }
            with mock.patch.dict(os.environ, env, clear=False):
                self.assertEqual(user_config_dir("ai"), Path(tmp) / "cfg" / "kanama" / "ai")
                self.assertEqual(user_cache_dir("daemon"), Path(tmp) / "cache" / "kanama" / "daemon")
                self.assertEqual(user_data_dir("vault"), Path(tmp) / "data" / "kanama" / "vault")
                self.assertEqual(system_config_dir("shield"), Path(tmp) / "etc" / "shield")

    def test_load_json_handles_missing_and_corrupt_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.json"
            default = {"a": 1}
            loaded = load_json(missing, default=default)
            self.assertEqual(loaded, {"a": 1})
            loaded["a"] = 99
            self.assertEqual(default["a"], 1)

            corrupt = Path(tmp) / "corrupt.json"
            corrupt.write_text("{not valid json", encoding="utf-8")
            self.assertEqual(load_json(corrupt, default={"ok": True}), {"ok": True})

    def test_save_json_atomic_writes_clean_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nested" / "state.json"
            save_json_atomic(target, {"mode": "focus", "count": 3})
            self.assertEqual(load_json(target), {"mode": "focus", "count": 3})
            leftovers = [p for p in target.parent.iterdir() if p.name.endswith(".tmp")]
            self.assertEqual(leftovers, [])

    def test_kanama_config_nested_keys_reload_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "settings.json"
            cfg = KanamaConfig(cfg_path, defaults={"theme": "aura-dark", "ai": {"keep_alive": "30m"}})
            self.assertEqual(cfg.get("theme"), "aura-dark")
            self.assertEqual(cfg.get("ai.keep_alive"), "30m")

            cfg.set("ai.model", "qwen2.5:3b")
            reloaded = KanamaConfig(cfg_path, defaults={"theme": "aura-dark", "ai": {"keep_alive": "30m"}})
            self.assertEqual(reloaded.get("ai.model"), "qwen2.5:3b")

            reloaded.reset()
            self.assertIsNone(reloaded.get("ai.model"))
            self.assertEqual(reloaded.get("theme"), "aura-dark")


class KanamaCoreSysTests(unittest.TestCase):
    def test_run_cmd_executes_python_and_captures_output(self) -> None:
        res = run_cmd([sys.executable, "-c", "print('kanama-ok')"], timeout=5.0)
        self.assertIsInstance(res, CommandResult)
        self.assertTrue(res.ok)
        self.assertEqual(res.returncode, 0)
        self.assertEqual(res.output, "kanama-ok")
        self.assertFalse(res.timed_out)
        self.assertGreaterEqual(res.elapsed_ms, 0.0)
        self.assertTrue(res.to_dict()["ok"])

    def test_run_cmd_handles_missing_binary(self) -> None:
        res = run_cmd(["definitely-nonexistent-kanama-binary-xyz"], timeout=2.0)
        self.assertFalse(res.ok)
        self.assertEqual(res.returncode, 127)
        self.assertIn("command not found", res.stderr)

    def test_run_cmd_handles_timeout(self) -> None:
        res = run_cmd([sys.executable, "-c", "import time; time.sleep(2)"], timeout=0.1)
        self.assertFalse(res.ok)
        self.assertTrue(res.timed_out)
        self.assertEqual(res.returncode, 124)

    def test_which_any_finds_python(self) -> None:
        found = which_any("nonexistent-bin-1", Path(sys.executable).name)
        self.assertIsNotNone(found)


class KanamaCoreTelemetryTests(unittest.TestCase):
    def _build_fake_proc_sys(self, root: Path) -> tuple[Path, Path]:
        proc = root / "proc"
        sysfs = root / "sys"
        (proc / "net").mkdir(parents=True)
        (proc / "101").mkdir(parents=True)
        (proc / "202").mkdir(parents=True)
        (sysfs / "block" / "zram0").mkdir(parents=True)
        (sysfs / "class" / "drm" / "card0" / "device").mkdir(parents=True)
        (sysfs / "class" / "power_supply" / "BAT0").mkdir(parents=True)
        (sysfs / "class" / "thermal" / "thermal_zone0").mkdir(parents=True)

        (proc / "stat").write_text(
            "cpu  100 0 50 850 0 0 0 0 0 0\n"
            "cpu0 60 0 20 420 0 0 0 0 0 0\n",
            encoding="utf-8",
        )
        (proc / "loadavg").write_text("0.42 0.35 0.28 1/312 1234\n", encoding="utf-8")
        (proc / "meminfo").write_text(
            "MemTotal:       16384000 kB\n"
            "MemAvailable:   12288000 kB\n"
            "SwapTotal:       4096000 kB\n"
            "SwapFree:        3072000 kB\n",
            encoding="utf-8",
        )
        (sysfs / "block" / "zram0" / "mm_stat").write_text(
            f"{200 * 1024 * 1024} {50 * 1024 * 1024} {55 * 1024 * 1024} 0 0 0 0\n",
            encoding="utf-8",
        )
        (sysfs / "class" / "drm" / "card0" / "device" / "vendor").write_text("0x1002\n", encoding="utf-8")
        (sysfs / "class" / "drm" / "card0" / "device" / "gpu_busy_percent").write_text("37\n", encoding="utf-8")
        (sysfs / "class" / "drm" / "card0" / "device" / "mem_info_vram_total").write_text(
            str(8 * 1024 * 1024 * 1024), encoding="utf-8"
        )
        (sysfs / "class" / "drm" / "card0" / "device" / "mem_info_vram_used").write_text(
            str(2 * 1024 * 1024 * 1024), encoding="utf-8"
        )
        (proc / "diskstats").write_text(
            " 259 0 nvme0n1 10 0 2048 0 5 0 4096 0 0 0 0\n"
            " 259 1 nvme0n1p1 10 0 1024 0 5 0 1024 0 0 0 0\n",
            encoding="utf-8",
        )
        (proc / "net" / "dev").write_text(
            "Inter-|   Receive\n"
            " face |bytes packets errs drop fifo frame compressed multicast|bytes packets\n"
            "    lo: 1000 10 0 0 0 0 0 0 1000 10 0 0 0 0 0 0\n"
            " wlan0: 65536 120 0 0 0 0 0 0 32768 80 0 0 0 0 0 0\n",
            encoding="utf-8",
        )
        (sysfs / "class" / "power_supply" / "BAT0" / "status").write_text("Discharging\n", encoding="utf-8")
        (sysfs / "class" / "power_supply" / "BAT0" / "capacity").write_text("82\n", encoding="utf-8")
        (sysfs / "class" / "power_supply" / "BAT0" / "cycle_count").write_text("45\n", encoding="utf-8")
        (sysfs / "class" / "power_supply" / "BAT0" / "energy_full").write_text("45000000\n", encoding="utf-8")
        (sysfs / "class" / "power_supply" / "BAT0" / "energy_full_design").write_text("50000000\n", encoding="utf-8")
        (sysfs / "class" / "power_supply" / "BAT0" / "charge_control_end_threshold").write_text("80\n", encoding="utf-8")
        (sysfs / "class" / "thermal" / "thermal_zone0" / "type").write_text("x86_pkg_temp\n", encoding="utf-8")
        (sysfs / "class" / "thermal" / "thermal_zone0" / "temp").write_text("48500\n", encoding="utf-8")

        (proc / "101" / "stat").write_text(
            "101 (kanama-daemon) S 1 1 1 0 -1 0 0 0 0 0 120 30 0 0 20 0 1 0 0 0 0 1024\n",
            encoding="utf-8",
        )
        (proc / "202" / "stat").write_text(
            "202 (plasma-shell) S 1 1 1 0 -1 0 0 0 0 0 300 50 0 0 20 0 1 0 0 0 0 4096\n",
            encoding="utf-8",
        )
        return proc, sysfs

    def test_cpu_usage_and_memory_zram(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc, sysfs = self._build_fake_proc_sys(Path(tmp))
            s1 = read_cpu_stat(proc)
            (proc / "stat").write_text(
                "cpu  150 0 50 900 0 0 0 0 0 0\n"
                "cpu0 80 0 20 450 0 0 0 0 0 0\n",
                encoding="utf-8",
            )
            s2 = read_cpu_stat(proc)
            usage = compute_cpu_usage(s1, s2)
            self.assertEqual(usage["cpu"], 50.0)
            self.assertEqual(usage["cpu0"], 40.0)

            mem = read_memory_info(proc, sysfs)
            self.assertEqual(mem["percent"], 25.0)
            self.assertEqual(mem["zram_orig_mb"], 200.0)
            self.assertEqual(mem["zram_ratio"], 4.0)

    def test_gpu_disk_net_battery_thermals_and_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc, sysfs = self._build_fake_proc_sys(Path(tmp))
            gpus = read_gpu_info(sysfs, query_nvidia=False)
            self.assertEqual(len(gpus), 1)
            self.assertEqual(gpus[0]["vendor"], "amd")
            self.assertEqual(gpus[0]["busy_percent"], 37.0)

            disks = read_disk_io(proc)
            self.assertIn("nvme0n1", disks)
            self.assertNotIn("nvme0n1p1", disks)
            self.assertEqual(disks["nvme0n1"]["read_bytes"], 2048 * 512)

            net = read_net_io(proc)
            self.assertIn("wlan0", net)
            self.assertNotIn("lo", net)
            self.assertEqual(net["wlan0"]["rx_bytes"], 65536)

            bats = read_battery_info(sysfs)
            self.assertEqual(bats[0]["health_percent"], 90.0)
            self.assertEqual(bats[0]["charge_limit_percent"], 80)

            therms = read_thermals(sysfs)
            self.assertEqual(therms[0]["temp_c"], 48.5)

            procs = read_top_processes(limit=5, proc_root=proc)
            self.assertEqual(procs[0]["name"], "plasma-shell")

            snap = collect_snapshot(proc_root=proc, sys_root=sysfs, top_n=2)
            self.assertEqual(snap["loadavg"], (0.42, 0.35, 0.28))
            self.assertEqual(len(snap["top_processes"]), 2)


class KanamaCorePolkitTests(unittest.TestCase):
    def test_build_privileged_cmd_uses_pkexec_when_not_root(self) -> None:
        with mock.patch("kanama_core.polkit.is_root", return_value=False), \
             mock.patch("kanama_core.polkit.which_any", return_value="/usr/bin/pkexec"):
            cmd = build_privileged_cmd(["/usr/local/bin/kanama-shield", "audit"])
        self.assertEqual(cmd, ["/usr/bin/pkexec", "/usr/local/bin/kanama-shield", "audit"])

    def test_build_privileged_cmd_skips_pkexec_when_root(self) -> None:
        with mock.patch("kanama_core.polkit.is_root", return_value=True):
            cmd = build_privileged_cmd(["/usr/local/bin/kanama-shield", "audit"])
        self.assertEqual(cmd, ["/usr/local/bin/kanama-shield", "audit"])

    def test_run_privileged_delegates_to_run_cmd(self) -> None:
        fake_res = CommandResult(cmd=["/usr/bin/pkexec", "true"], returncode=0, stdout="", stderr="")
        with mock.patch("kanama_core.polkit.build_privileged_cmd", return_value=["/usr/bin/pkexec", "true"]), \
             mock.patch("kanama_core.polkit.run_cmd", return_value=fake_res) as run_mock:
            res = run_privileged(["true"], timeout=10.0)
        self.assertTrue(res.ok)
        run_mock.assert_called_once()

    def test_check_authorized_handles_root_and_missing_pkcheck(self) -> None:
        with mock.patch("kanama_core.polkit.is_root", return_value=True):
            self.assertTrue(check_authorized("org.kanama.os.shield"))
        with mock.patch("kanama_core.polkit.is_root", return_value=False), \
             mock.patch("kanama_core.polkit.which_any", return_value=None):
            self.assertFalse(check_authorized("org.kanama.os.shield"))

    def test_policy_xml_is_valid_and_has_expected_actions(self) -> None:
        policy_path = (
            ROOT
            / "config"
            / "includes.chroot"
            / "usr"
            / "share"
            / "polkit-1"
            / "actions"
            / "org.kanama.os.policy"
        )
        tree = ET.parse(policy_path)
        root = tree.getroot()
        self.assertEqual(root.tag, "policyconfig")
        action_ids = {el.attrib["id"] for el in root.findall("action")}
        self.assertEqual(
            action_ids,
            {
                "org.kanama.os.shield",
                "org.kanama.os.netguard",
                "org.kanama.os.power",
                "org.kanama.os.doctor",
                "org.kanama.os.timevault",
                "org.kanama.os.updater",
            },
        )


class KanamaSystemdAndTuningTests(unittest.TestCase):
    def test_systemd_units_have_valid_sections(self) -> None:
        etc = ROOT / "config" / "includes.chroot" / "etc"
        units = [
            (etc / "systemd" / "user" / "kanama-daemon.service", "[Service]"),
            (etc / "systemd" / "user" / "kanama-indexer.service", "[Service]"),
            (etc / "systemd" / "user" / "kanama-vault-autolock.service", "[Service]"),
            (etc / "systemd" / "system" / "kanama-snapshot-timer.service", "[Service]"),
            (etc / "systemd" / "system" / "kanama-snapshot-timer.timer", "[Timer]"),
        ]
        for path, section in units:
            text = path.read_text(encoding="utf-8")
            self.assertIn("[Unit]", text, f"Missing [Unit] in {path.name}")
            self.assertIn(section, text, f"Missing {section} in {path.name}")

    def test_zero_lag_configs_present_and_well_formed(self) -> None:
        etc = ROOT / "config" / "includes.chroot" / "etc"
        self.assertIn("ALGO=zstd", (etc / "default" / "zramswap").read_text(encoding="utf-8"))
        self.assertIn("kanama-daemon", (etc / "default" / "earlyoom").read_text(encoding="utf-8"))
        sysctl_text = (etc / "sysctl.d" / "98-kanama-zerolag.conf").read_text(encoding="utf-8")
        self.assertIn("vm.page-cluster = 0", sysctl_text)
        self.assertIn("net.ipv4.tcp_congestion_control = bbr", sysctl_text)
        pw_text = (etc / "pipewire" / "pipewire.conf.d" / "99-kanama-rt.conf").read_text(encoding="utf-8")
        self.assertIn("libpipewire-module-rt", pw_text)
        limits_text = (etc / "security" / "limits.d" / "99-kanama-rt.conf").read_text(encoding="utf-8")
        self.assertIn("rtprio", limits_text)


if __name__ == "__main__":
    unittest.main()
