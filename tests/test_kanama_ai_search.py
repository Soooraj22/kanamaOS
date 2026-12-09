"""Unit tests for Kanama OS Search, Hub, AI, Automation, Voice, and Captions."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import json
import os
import sys
import tempfile
import time
import unittest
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


kanama_search = load_tool("kanama_search_ext", "kanama-search")
kanama_hub = load_tool("kanama_hub", "kanama-hub")
kanama_ai = load_tool("kanama_ai_ext", "kanama-ai")
kanama_automate = load_tool("kanama_automate", "kanama-automate")
kanama_voice = load_tool("kanama_voice_ext", "kanama-voice")
kanama_captions = load_tool("kanama_captions", "kanama-captions")


class KanamaSearchFTS5AndRAGTests(unittest.TestCase):
    def test_index_roots_fts5_query_and_incremental_skip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            docs = tmp_path / "Documents"
            docs.mkdir()
            (docs / "architecture.md").write_text(
                "# Kanama Architecture\nZero-lag pre-warmed daemon with zstd zram.\n" * 25,
                encoding="utf-8",
            )
            db = tmp_path / "search.db"

            res1 = kanama_search.index_roots([docs], db_path=db)
            self.assertEqual(res1["indexed_files"], 1)
            self.assertGreaterEqual(res1["indexed_chunks"], 2)

            res2 = kanama_search.index_roots([docs], db_path=db)
            self.assertEqual(res2["indexed_files"], 0)
            self.assertEqual(res2["skipped_unchanged"], 1)

            t0 = time.perf_counter()
            hits = kanama_search.query_fts("daemon", db_path=db, use_daemon=False)
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            self.assertGreaterEqual(len(hits), 1)
            self.assertEqual(hits[0]["title"], "architecture.md")
            self.assertLess(elapsed_ms, 50.0)

            setting_hits = kanama_search.query_fts("usbguard", kind="setting", db_path=db, use_daemon=False)
            self.assertEqual(len(setting_hits), 1)
            self.assertEqual(setting_hits[0]["kind"], "setting")

            rag_hits = kanama_search.query_rag("zstd zram", db_path=db)
            self.assertGreaterEqual(len(rag_hits), 1)
            self.assertIn("zram", rag_hits[0]["content"])


class KanamaHubSpotlightTests(unittest.TestCase):
    def test_safe_math_and_converters(self) -> None:
        self.assertEqual(kanama_hub.safe_eval_math("2 + 3 * 4"), 14.0)
        self.assertEqual(kanama_hub.safe_eval_math("sqrt(81)"), 9.0)
        self.assertIsNone(kanama_hub.safe_eval_math("__import__('os').system('id')"))

        temp = kanama_hub.convert_units_or_currency("100 c to f")
        self.assertIsNotNone(temp)
        self.assertEqual(temp["title"], "212.0 °F")

        fx = kanama_hub.convert_units_or_currency("100 USD to EUR")
        self.assertEqual(fx["title"], "92.0 EUR")

        tz = kanama_hub.convert_units_or_currency("10:00 UTC to IST")
        self.assertEqual(tz["title"], "15:30 IST")

        col = kanama_hub.convert_color("#38BDF8")
        self.assertEqual(col["title"], "rgb(56, 189, 248)")

    def test_query_spotlight_combines_instant_and_daemon(self) -> None:
        def _fake_daemon(method: str, params=None, **_kw):
            if method == "apps.search":
                return {"ok": True, "apps": [{"name": "Konsole", "exec": "konsole"}]}
            if method == "search.query":
                return {"ok": True, "results": [{"title": "notes.md", "path": "/docs/notes.md", "kind": "file"}]}
            return {"ok": False}

        with mock.patch.object(kanama_hub, "daemon_request", side_effect=_fake_daemon):
            res = kanama_hub.query_spotlight("10 km to mi")
            self.assertIsNotNone(res["instant"])
            self.assertEqual(res["results"][0]["kind"], "unit")

            res2 = kanama_hub.query_spotlight("konsole")
            self.assertTrue(any(r["title"] == "Konsole" for r in res2["results"]))


class KanamaCopilotTests(unittest.TestCase):
    def test_hardware_aware_model_selection(self) -> None:
        self.assertEqual(kanama_ai.select_optimal_model(ram_mb=8000, vram_mb=0)["model"], "llama3.2:1b")
        self.assertEqual(kanama_ai.select_optimal_model(ram_mb=16384, vram_mb=0)["model"], "qwen2.5:3b")
        self.assertEqual(kanama_ai.select_optimal_model(ram_mb=16384, vram_mb=8192)["model"], "qwen2.5:7b")
        self.assertEqual(kanama_ai.select_optimal_model(ram_mb=32768, vram_mb=12288)["model"], "qwen2.5:14b")

    def test_ollama_and_llamacpp_streaming(self) -> None:
        ndjson = (
            json.dumps({"message": {"content": "Hello "}}) + "\n"
            + json.dumps({"message": {"content": "Kanama!"}}) + "\n"
        ).encode("utf-8")
        fake_resp = mock.MagicMock()
        fake_resp.__enter__.return_value = io.BytesIO(ndjson)
        with mock.patch("urllib.request.urlopen", return_value=fake_resp) as url_mock:
            tokens = list(kanama_ai.stream_chat([{"role": "user", "content": "hi"}], backend="ollama"))
        self.assertEqual("".join(tokens), "Hello Kanama!")
        req_sent = url_mock.call_args.args[0]
        self.assertEqual(json.loads(req_sent.data.decode("utf-8"))["keep_alive"], "30m")

        sse = (
            'data: {"choices":[{"delta":{"content":"Stream "}}]}\n'
            'data: {"choices":[{"delta":{"content":"OK"}}]}\n'
            "data: [DONE]\n"
        ).encode("utf-8")
        fake_sse = mock.MagicMock()
        fake_sse.__enter__.return_value = io.BytesIO(sse)
        with mock.patch("urllib.request.urlopen", return_value=fake_sse):
            tokens2 = list(kanama_ai.stream_chat([{"role": "user", "content": "hi"}], backend="llamacpp"))
        self.assertEqual("".join(tokens2), "Stream OK")

    def test_deterministic_fallback_and_safe_os_agent(self) -> None:
        math_fb = kanama_ai.deterministic_fallback("12 * 8")
        self.assertEqual(math_fb["reply"], "= 96")

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_ai, "stream_chat", side_effect=OSError("offline")), \
                 mock.patch.object(kanama_ai, "run_cmd") as run_mock:
                res = kanama_ai.ask_copilot("enable focus mode", use_rag=False, execute_confirmed=False)
                self.assertEqual(res["source"], "deterministic-intent")
                self.assertTrue(res["intent"]["requires_confirmation"])
                run_mock.assert_not_called()


class KanamaAutomateTests(unittest.TestCase):
    def test_natural_language_rules_and_folder_organizer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            dl = tmp_path / "Downloads"
            dl.mkdir()
            (dl / "photo.png").write_bytes(b"png")
            (dl / "report.pdf").write_bytes(b"pdf")
            (dl / "bundle.zip").write_bytes(b"zip")

            org = kanama_automate.organize_folder(dl)
            self.assertEqual(org["count"], 3)
            self.assertTrue((dl / "Images" / "photo.png").is_file())
            self.assertTrue((dl / "Documents" / "report.pdf").is_file())
            self.assertTrue((dl / "Archives" / "bundle.zip").is_file())

            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                r1 = kanama_automate.add_natural_rule("When battery drops below 20%, enable battery saver")
                self.assertEqual(r1["trigger"]["type"], "battery")
                r2 = kanama_automate.add_natural_rule("Enable Shield on public Wi-Fi")
                self.assertEqual(r2["trigger"]["type"], "wifi")

                with mock.patch.object(kanama_automate, "run_cmd") as run_mock:
                    run_mock.return_value = mock.MagicMock(to_dict=lambda: {"ok": True})
                    executed = kanama_automate.evaluate_rules({"battery_percent": 15, "wifi_untrusted": True})
                    self.assertEqual(len(executed), 2)
                    self.assertEqual(run_mock.call_count, 2)


class KanamaVoiceExtendedTests(unittest.TestCase):
    def test_whisper_transcribe_and_espeak_tts_and_routing(self) -> None:
        self.assertEqual(kanama_voice.route_transcript("open clipboard"), ["kanama-clip", "gui"])
        self.assertEqual(kanama_voice.route_transcript("run shield audit"), ["kanama-shield", "audit"])

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            wav = tmp_path / "mic.wav"
            wav.write_bytes(b"RIFFfake")
            model = tmp_path / "ggml-base.en.bin"
            model.write_bytes(b"ggml")

            fake_tr = CommandResult(cmd=["whisper-cli"], returncode=0, stdout="  Enable focus mode  \n", stderr="")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_voice, "which_any", return_value="/usr/bin/whisper-cli"), \
                 mock.patch.object(kanama_voice, "run_cmd", return_value=fake_tr):
                res = kanama_voice.transcribe_audio(wav, model_path=model)
                self.assertTrue(res["ok"])
                self.assertEqual(res["text"], "Enable focus mode")

            fake_tts = CommandResult(cmd=["espeak-ng"], returncode=0, stdout="", stderr="")
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_voice, "which_any", side_effect=[None, None, "/usr/bin/espeak-ng"]), \
                 mock.patch.object(kanama_voice, "run_cmd", return_value=fake_tts):
                tts = kanama_voice.speak_text("Focus mode enabled")
                self.assertTrue(tts["ok"])
                self.assertEqual(tts["backend"], "espeak-ng")


class KanamaCaptionsTests(unittest.TestCase):
    def test_live_caption_buffer_and_srt_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}, clear=False):
                st = kanama_captions.start_session(source="monitor")
                self.assertTrue(st["active"])
                kanama_captions.append_caption("Welcome to Kanama OS.", start_s=100.0, duration_s=2.0)
                kanama_captions.append_caption("Offline live captions work.", start_s=102.5, duration_s=2.5)

                srt_path = tmp_path / "meeting.srt"
                exp = kanama_captions.export_srt(srt_path)
                self.assertTrue(exp["ok"])
                self.assertEqual(exp["count"], 2)
                srt_text = srt_path.read_text(encoding="utf-8")
                self.assertIn("00:00:00,000 --> 00:00:02,000", srt_text)
                self.assertIn("Offline live captions work.", srt_text)

                stopped = kanama_captions.stop_session()
                self.assertFalse(stopped["active"])


if __name__ == "__main__":
    unittest.main()
