"""Unit tests for Kanama OS CLI tools (kanama-doctor and kanama-ai)."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def load_script_module(name: str, rel_path: str):
    path = ROOT / rel_path
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


doctor = load_script_module("kanama_doctor", "config/includes.chroot/usr/local/bin/kanama-doctor")
kanama_ai = load_script_module("kanama_ai", "config/includes.chroot/usr/local/bin/kanama-ai")
kanama_mode = load_script_module("kanama_mode", "config/includes.chroot/usr/local/bin/kanama-mode")
kanama_search = load_script_module("kanama_search", "config/includes.chroot/usr/local/bin/kanama-search")
kanama_voice = load_script_module("kanama_voice", "config/includes.chroot/usr/local/bin/kanama-voice")
kanama_shield = load_script_module("kanama_shield", "config/includes.chroot/usr/local/bin/kanama-shield")
kanama_netguard = load_script_module("kanama_netguard", "config/includes.chroot/usr/local/bin/kanama-netguard")
kanama_power = load_script_module("kanama_power", "config/includes.chroot/usr/local/bin/kanama-power")


class KanamaDoctorTests(unittest.TestCase):
    def test_check_disk_returns_valid_result(self) -> None:
        res = doctor.check_disk(str(ROOT))
        self.assertEqual(res.name, "disk")
        self.assertIn(res.status, ("ok", "warn"))
        self.assertIn("GB free", res.detail)

    def test_check_flatpak_detects_flathub(self) -> None:
        with mock.patch.object(doctor, "check_command_output", return_value=(0, "flathub\tsystem")):
            res = doctor.check_flatpak()
        self.assertEqual(res.status, "ok")
        self.assertIn("Flathub", res.detail)

    def test_check_systemd_failed_handles_clean_state(self) -> None:
        with mock.patch.object(doctor, "check_command_output", return_value=(0, "")):
            res = doctor.check_systemd_failed()
        self.assertEqual(res.status, "ok")

    def test_check_firewall_active(self) -> None:
        with mock.patch.object(doctor, "check_command_output", return_value=(0, "Status: active")):
            res = doctor.check_firewall()
        self.assertEqual(res.status, "ok")


class KanamaAITests(unittest.TestCase):
    def test_ask_ollama_parses_json_response(self) -> None:
        fake_body = json.dumps({"response": "Hello from local AI!"}).encode("utf-8")
        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value = io.BytesIO(fake_body)

        with mock.patch("urllib.request.urlopen", return_value=fake_resp):
            reply = kanama_ai.ask_ollama("Hi")
        self.assertEqual(reply, "Hello from local AI!")


class KanamaModeTests(unittest.TestCase):
    def test_apply_focus_mode_writes_state_and_enables_dnd(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "kanama-mode.json"
            with mock.patch.object(kanama_mode, "STATE_FILE", state_path), \
                 mock.patch.object(kanama_mode, "set_power_profile", return_value=(True, "balanced")), \
                 mock.patch.object(kanama_mode, "set_dnd") as dnd_mock:
                state = kanama_mode.apply_mode("focus")
                dnd_mock.assert_called_once_with(True)
                self.assertEqual(state["mode"], "focus")
                self.assertTrue(state["dnd"])
                self.assertTrue(state_path.is_file())


class KanamaSearchAndVoiceTests(unittest.TestCase):
    def test_search_files_ranks_name_and_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "notes.md").write_text("Kanama OS Btrfs snapshot guide\n", encoding="utf-8")
            (root / "other.txt").write_text("unrelated text\n", encoding="utf-8")
            hits = kanama_search.search_files("btrfs snapshot", [root])
            self.assertEqual(len(hits), 1)
            self.assertIn("notes.md", hits[0].path)
            self.assertIn("Btrfs snapshot", hits[0].snippet)

    def test_voice_routes_commands(self) -> None:
        self.assertEqual(kanama_voice.route_transcript("Enable focus mode"), ["kanama-mode", "focus"])
        self.assertEqual(kanama_voice.route_transcript("Run health check"), ["kanama-doctor"])
        self.assertEqual(kanama_voice.route_transcript("find tax invoice"), ["kanama-search", "tax invoice"])
        self.assertEqual(kanama_voice.route_transcript("explain linux"), ["kanama-ai", "explain linux"])


class KanamaSecurityAndPowerTests(unittest.TestCase):
    def test_shield_audit_returns_valid_score(self) -> None:
        report = kanama_shield.audit_system()
        self.assertIn("score", report)
        self.assertEqual(report["total"], 12)

    def test_netguard_enable_and_disable_preserves_existing_hosts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hosts = Path(tmp) / "hosts"
            hosts.write_text("127.0.0.1 localhost\n", encoding="utf-8")
            count = kanama_netguard.enable_netguard(hosts)
            self.assertGreater(count, 0)
            self.assertTrue(kanama_netguard.is_enabled(hosts))
            kanama_netguard.disable_netguard(hosts)
            self.assertFalse(kanama_netguard.is_enabled(hosts))
            self.assertEqual(hosts.read_text(encoding="utf-8"), "127.0.0.1 localhost\n")

    def test_power_charge_limit_validation_and_write(self) -> None:
        with self.assertRaises(ValueError):
            kanama_power.set_charge_limit(20)
        with tempfile.TemporaryDirectory() as tmp:
            bat = Path(tmp) / "BAT0"
            bat.mkdir()
            thresh = bat / "charge_control_end_threshold"
            thresh.write_text("100\n", encoding="utf-8")
            updated = kanama_power.set_charge_limit(80, base=Path(tmp))
            self.assertEqual(len(updated), 1)
            self.assertEqual(thresh.read_text(encoding="utf-8").strip(), "80")


if __name__ == "__main__":
    unittest.main()
