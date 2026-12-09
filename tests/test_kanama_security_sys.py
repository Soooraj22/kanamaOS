"""Unit tests for Kanama OS Security, Recovery, System, and Continuity tools."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "config" / "includes.chroot" / "usr" / "local" / "lib" / "kanama"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from kanama_core import CommandResult  # noqa: E402


def load_tool(name: str, bin_name: str):
    path = ROOT / "config" / "includes.chroot" / "usr" / "local" / "bin" / bin_name
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


kanama_shield = load_tool("kanama_shield_ext", "kanama-shield")
kanama_netguard = load_tool("kanama_netguard_ext", "kanama-netguard")
kanama_vault = load_tool("kanama_vault_ext", "kanama-vault")
kanama_timevault = load_tool("kanama_timevault", "kanama-timevault")
kanama_monitor = load_tool("kanama_monitor", "kanama-monitor")
kanama_sandbox = load_tool("kanama_sandbox", "kanama-sandbox")
kanama_updater = load_tool("kanama_updater", "kanama-updater")
kanama_doctor = load_tool("kanama_doctor_ext", "kanama-doctor")
kanama_power = load_tool("kanama_power_ext", "kanama-power")
kanama_drop = load_tool("kanama_drop", "kanama-drop")
kanama_gaming = load_tool("kanama_gaming", "kanama-gaming")


class KanamaShieldExtendedTests(unittest.TestCase):
    def test_12_point_audit_lockdown_profile_and_usbguard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_shield, "which_any", return_value="/usr/bin/dummy"), \
                 mock.patch.object(kanama_shield, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="1: allow id 1d6b:0002\n", stderr="")), \
                 mock.patch.object(kanama_shield, "run_privileged", return_value=CommandResult(cmd=["pkexec"], returncode=0, stdout="", stderr="")):
                audit = kanama_shield.audit_system()
                self.assertEqual(audit["total"], 12)

                ld = kanama_shield.set_profile("lockdown")
                self.assertEqual(ld["profile"], "lockdown")
                self.assertTrue(ld["mic_killed"])
                self.assertTrue(ld["bluetooth_blocked"])

                usb = kanama_shield.usb_action("list")
                self.assertTrue(usb["ok"])
                self.assertEqual(len(usb["devices"]), 1)


class KanamaNetGuardExtendedTests(unittest.TestCase):
    def test_categories_allowlist_denylist_and_backup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            hosts = tmp_path / "hosts"
            hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")

            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                kanama_netguard.add_list_entry("allowlist", "doubleclick.net")
                kanama_netguard.add_list_entry("denylist", "evil-tracker.example")

                count = kanama_netguard.enable_netguard(hosts, categories=["ads"])
                self.assertGreater(count, 0)
                content = hosts.read_text(encoding="utf-8")
                self.assertNotIn("doubleclick.net", content)
                self.assertIn("0.0.0.0 evil-tracker.example", content)
                self.assertTrue((tmp_path / "hosts.kanama.bak").is_file())


class KanamaVaultTests(unittest.TestCase):
    def test_init_unlock_lock_and_mount_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cdir = tmp_path / "cipher"
            mdir = tmp_path / "Vault"
            mounts = tmp_path / "mounts"
            mounts.write_text(f"gocryptfs {mdir.resolve()} fuse.gocryptfs rw 0 0\n", encoding="utf-8")

            self.assertTrue(kanama_vault.is_unlocked(mdir, proc_mounts=mounts))
            with self.assertRaises(ValueError):
                kanama_vault.init_vault("123", cipher_dir=cdir, mount_dir=mdir)

            fake_ok = CommandResult(cmd=["gocryptfs"], returncode=0, stdout="", stderr="")
            with mock.patch.object(kanama_vault, "which_any", return_value="/usr/bin/gocryptfs"), \
                 mock.patch.object(kanama_vault, "run_cmd", return_value=fake_ok), \
                 mock.patch.object(kanama_vault, "is_unlocked", side_effect=[False, True]):
                init_res = kanama_vault.init_vault("strongpassphrase", cipher_dir=cdir, mount_dir=mdir)
                self.assertTrue(init_res["ok"])
                un_res = kanama_vault.unlock_vault("strongpassphrase", cipher_dir=cdir, mount_dir=mdir)
                self.assertTrue(un_res["unlocked"])
                lk_res = kanama_vault.lock_vault(mdir)
                self.assertTrue(lk_res["locked"])


class KanamaTimeVaultTests(unittest.TestCase):
    def test_timeshift_list_parsing_create_diff_and_restore(self) -> None:
        sample = (
            "Num     Name                 Tags  Description\n"
            "----------------------------------------------\n"
            "0    >  2026-12-01_10-00-00  O     pre-update\n"
            "1    >  2026-12-07_08-00-00  D     scheduled\n"
        )
        parsed = kanama_timevault.parse_timeshift_list(sample)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["id"], "2026-12-01_10-00-00")
        self.assertEqual(parsed[0]["label"], "pre-update")

        with tempfile.TemporaryDirectory() as tmp:
            fake_ok = CommandResult(cmd=["timeshift"], returncode=0, stdout="ok", stderr="")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_timevault, "which_any", return_value="/usr/bin/timeshift"), \
                 mock.patch.object(kanama_timevault, "run_privileged", return_value=fake_ok):
                snap = kanama_timevault.create_snapshot(label="before-upgrade", auto=False)
                self.assertTrue(snap["backend_ok"])
                self.assertEqual(snap["label"], "before-upgrade")

                restored = kanama_timevault.restore_snapshot("2026-12-01_10-00-00")
                self.assertTrue(restored["ok"])


class KanamaMonitorTests(unittest.TestCase):
    def test_process_filter_guards_and_startup_toggle(self) -> None:
        fake_procs = [
            {"pid": 120, "name": "kanama-daemon", "state": "S", "rss_mb": 24.0},
            {"pid": 240, "name": "firefox", "state": "R", "rss_mb": 320.0},
        ]
        with mock.patch.object(kanama_monitor, "read_top_processes", return_value=fake_procs):
            filtered = kanama_monitor.list_processes(query="kanama")
            self.assertEqual(len(filtered), 1)
            self.assertEqual(filtered[0]["pid"], 120)

        with self.assertRaises(ValueError):
            kanama_monitor.signal_process(1, kanama_monitor.signal.SIGTERM)

        with tempfile.TemporaryDirectory() as tmp:
            autostart = Path(tmp) / "autostart"
            autostart.mkdir()
            (autostart / "demo.desktop").write_text(
                "[Desktop Entry]\nName=Demo App\nExec=demo\n",
                encoding="utf-8",
            )
            apps = kanama_monitor.list_startup_apps((autostart,))
            self.assertTrue(apps[0]["enabled"])

            kanama_monitor.toggle_startup_app("demo", False, user_autostart_dir=autostart)
            apps2 = kanama_monitor.list_startup_apps((autostart,))
            self.assertFalse(apps2[0]["enabled"])


class KanamaSandboxTests(unittest.TestCase):
    def test_bwrap_zero_network_and_distrobox_dev_container(self) -> None:
        with mock.patch.object(kanama_sandbox, "which_any", return_value="/usr/bin/bwrap"):
            cmd, backend = kanama_sandbox.build_sandbox_command(["firefox"], allow_net=False)
            self.assertEqual(backend, "bwrap")
            self.assertIn("--unshare-net", cmd)
            self.assertEqual(cmd[-2:], ["--", "firefox"])

        with mock.patch.object(kanama_sandbox, "which_any", side_effect=[None, "/usr/bin/firejail"]):
            cmd2, backend2 = kanama_sandbox.build_sandbox_command(["curl"], allow_net=False)
            self.assertEqual(backend2, "firejail")
            self.assertIn("--net=none", cmd2)

        fake_ok = CommandResult(cmd=["distrobox"], returncode=0, stdout="created", stderr="")
        with mock.patch.object(kanama_sandbox, "which_any", return_value="/usr/bin/distrobox"), \
             mock.patch.object(kanama_sandbox, "run_cmd", return_value=fake_ok):
            dc = kanama_sandbox.create_dev_container("rust")
            self.assertTrue(dc["ok"])
            self.assertEqual(dc["name"], "kanama-rust")


class KanamaUpdaterTests(unittest.TestCase):
    def test_check_and_apply_updates_with_pre_snapshot(self) -> None:
        def _fake_run(cmd, **_kw):
            joined = " ".join(cmd)
            if "list --upgradable" in joined:
                return CommandResult(cmd=cmd, returncode=0, stdout="Listing...\nopenssl/stable 3.0 [upgradable from: 2.9]\n", stderr="")
            if "remote-ls" in joined:
                return CommandResult(cmd=cmd, returncode=0, stdout="org.mozilla.firefox\n", stderr="")
            if "get-updates" in joined:
                return CommandResult(cmd=cmd, returncode=0, stdout="• System Firmware New version: 1.4.2\n", stderr="")
            return CommandResult(cmd=cmd, returncode=0, stdout="ok", stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_updater, "which_any", return_value="/usr/bin/dummy"), \
                 mock.patch.object(kanama_updater, "run_cmd", side_effect=_fake_run), \
                 mock.patch.object(kanama_updater, "run_privileged", return_value=CommandResult(cmd=["x"], returncode=0, stdout="ok", stderr="")):
                chk = kanama_updater.check_updates()
                self.assertEqual(chk["apt"], ["openssl"])
                self.assertEqual(chk["flatpak"], ["org.mozilla.firefox"])
                self.assertEqual(chk["total_updates"], 3)

                app_res = kanama_updater.apply_updates(skip_snapshot=False)
                self.assertTrue(app_res["snapshot"]["ok"])
                self.assertTrue(app_res["results"]["apt"]["ok"])
                self.assertTrue(app_res["results"]["flatpak"]["ok"])
                self.assertTrue(app_res["results"]["firmware"]["ok"])


class KanamaDoctorAndPowerExtendedTests(unittest.TestCase):
    def test_doctor_diagnostics_and_autofix(self) -> None:
        with mock.patch.object(kanama_doctor, "check_flatpak", return_value=kanama_doctor.CheckResult("flatpak", "warn", "missing", True)), \
             mock.patch.object(kanama_doctor, "check_firewall", return_value=kanama_doctor.CheckResult("firewall", "warn", "inactive", True)), \
             mock.patch.object(kanama_doctor, "check_apt_health", return_value=kanama_doctor.CheckResult("apt", "ok", "clean", False)), \
             mock.patch.object(kanama_doctor, "check_kanama_daemon", return_value=kanama_doctor.CheckResult("kanama-daemon", "ok", "online", False)), \
             mock.patch.object(kanama_doctor, "which_any", return_value="/usr/bin/dummy"), \
             mock.patch.object(kanama_doctor, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="", stderr="")), \
             mock.patch.object(kanama_doctor, "run_privileged", return_value=CommandResult(cmd=["x"], returncode=0, stdout="", stderr="")):
            fixes = kanama_doctor.run_auto_fix()
            fix_names = [f["fix"] for f in fixes]
            self.assertIn("flathub-remote", fix_names)
            self.assertIn("ufw-enable", fix_names)

    def test_power_charge_limit_and_ac_battery_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            bat = tmp_path / "BAT0"
            bat.mkdir()
            thresh = bat / "charge_control_end_threshold"
            thresh.write_text("100\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                res = kanama_power.set_charge_limit(80, base=tmp_path)
                self.assertEqual(len(res), 1)
                self.assertEqual(thresh.read_text(encoding="utf-8").strip(), "80")

                with mock.patch.object(kanama_power, "which_any", return_value="/usr/bin/powerprofilesctl"), \
                     mock.patch.object(kanama_power, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="", stderr="")) as r_mock:
                    sw = kanama_power.apply_ac_battery_policy(on_ac=False)
                    self.assertEqual(sw["profile"], "power-saver")
                    self.assertTrue(sw["applied"])
                    self.assertIn("power-saver", r_mock.call_args.args[0])


class KanamaDropAndGamingTests(unittest.TestCase):
    def test_drop_server_token_auth_and_upload(self) -> None:
        self.assertEqual(kanama_drop.sanitize_filename("../../evil.txt"), "evil.txt")
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp) / "inbox"
            srv, url, tok = kanama_drop.create_drop_server(host="127.0.0.1", port=0, inbox=inbox, token="secret123")
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                base = url.split("/?")[0]
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}/?token=wrong", timeout=2.0)
                self.assertEqual(ctx.exception.code, 403)
                ctx.exception.close()

                req = urllib.request.Request(
                    f"{base}/?token={tok}",
                    data=b"hello-kanama-drop",
                    headers={"X-Filename": "../../note.txt"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=2.0) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(body["ok"])
                self.assertEqual((inbox / "note.txt").read_bytes(), b"hello-kanama-drop")
            finally:
                srv.shutdown()
                srv.server_close()
                t.join(timeout=2.0)

    def test_gaming_boost_mangohud_and_exe_runner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            conf = tmp_path / "MangoHud.conf"
            exe = tmp_path / "app.exe"
            exe.write_bytes(b"MZ")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_gaming, "which_any", return_value="/usr/bin/bottles-cli"), \
                 mock.patch.object(kanama_gaming, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="ok", stderr="")):
                gb = kanama_gaming.set_gameboost(True)
                self.assertTrue(gb["boost"])
                mh = kanama_gaming.set_mangohud(True, conf_path=conf)
                self.assertTrue(mh["mangohud"])
                self.assertIn("frametime", conf.read_text(encoding="utf-8"))
                run_res = kanama_gaming.run_windows_exe(exe)
                self.assertTrue(run_res["ok"])
                self.assertEqual(run_res["backend"], "bottles")


if __name__ == "__main__":
    unittest.main()
