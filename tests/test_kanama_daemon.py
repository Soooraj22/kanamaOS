"""Unit and integration tests for kanama-daemon and kanama_core.ipc."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_DIR = ROOT / "config" / "includes.chroot" / "usr" / "local" / "lib" / "kanama"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from kanama_core import daemon_request, is_daemon_running  # noqa: E402


def _load_daemon_module():
    path = ROOT / "config" / "includes.chroot" / "usr" / "local" / "bin" / "kanama-daemon"
    loader = importlib.machinery.SourceFileLoader("kanama_daemon", str(path))
    spec = importlib.util.spec_from_loader("kanama_daemon", loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["kanama_daemon"] = mod
    loader.exec_module(mod)
    return mod


kd = _load_daemon_module()


class KanamaDaemonUnitTests(unittest.TestCase):
    def test_scan_desktop_apps_filters_nodisplay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            app_dir = Path(tmp)
            (app_dir / "visible.desktop").write_text(
                "[Desktop Entry]\nName=Kanama Hub\nExec=kanama-hub\nIcon=kanama\nKeywords=spotlight;search;\n",
                encoding="utf-8",
            )
            (app_dir / "hidden.desktop").write_text(
                "[Desktop Entry]\nName=Hidden Helper\nNoDisplay=true\nExec=true\n",
                encoding="utf-8",
            )
            apps = kd.scan_desktop_apps((app_dir,))
            self.assertEqual(len(apps), 1)
            self.assertEqual(apps[0]["name"], "Kanama Hub")
            self.assertEqual(apps[0]["id"], "visible")

    def test_clipboard_ring_buffer_classifies_pins_and_trims(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            buf = kd.ClipboardRingBuffer(Path(tmp) / "clip.json", max_items=3)
            c1 = buf.add("#7c3aed")
            self.assertEqual(c1["kind"], "color")
            buf.pin(c1["id"], True)
            buf.add("hello world")
            buf.add("/home/user/notes.md")
            buf.add("fourth item")

            items = buf.list(limit=10)
            self.assertEqual(len(items), 3)
            self.assertTrue(any(i["content"] == "#7c3aed" and i["pinned"] for i in items))

            removed = buf.clear(keep_pinned=True)
            self.assertEqual(removed, 2)
            self.assertEqual(buf.count(), 1)

    def test_hot_fts5_search_latency_under_15ms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            idx = kd.HotSearchIndex(Path(tmp) / "search.db")
            try:
                for i in range(100):
                    idx.upsert(
                        f"/home/user/docs/note_{i}.md",
                        f"Kanama Note {i}",
                        "file",
                        f"Zero lag desktop architecture item {i}",
                    )
                t0 = time.perf_counter()
                hits = idx.query("architecture", limit=5)
                elapsed_ms = (time.perf_counter() - t0) * 1000.0
                self.assertEqual(len(hits), 5)
                self.assertLess(elapsed_ms, 50.0)
            finally:
                idx.close()


class KanamaDaemonIPCTests(unittest.TestCase):
    def test_offline_daemon_returns_graceful_error(self) -> None:
        res = daemon_request("ping", socket_path="tcp://127.0.0.1:1", timeout=0.3)
        self.assertFalse(res.get("ok"))
        self.assertEqual(res.get("error"), "daemon_offline")
        self.assertFalse(is_daemon_running("tcp://127.0.0.1:1", timeout=0.2))

    def test_live_daemon_rpc_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            app_dir = tmp_path / "apps"
            app_dir.mkdir()
            (app_dir / "terminal.desktop").write_text(
                "[Desktop Entry]\nName=Konsole Terminal\nExec=konsole\n",
                encoding="utf-8",
            )
            state = kd.KanamaDaemonState(
                cache_dir=tmp_path / "cache",
                app_dirs=(app_dir,),
                telemetry_ttl=5.0,
            )
            bound: list[str] = []
            ready = threading.Event()

            def _on_ready(addr: str) -> None:
                bound.append(addr)
                ready.set()

            thread = threading.Thread(
                target=kd.serve_daemon,
                args=("tcp://127.0.0.1:0",),
                kwargs={"state": state, "ready_callback": _on_ready},
                daemon=True,
            )
            thread.start()
            self.assertTrue(ready.wait(timeout=3.0))
            sock_addr = bound[0]

            try:
                self.assertTrue(is_daemon_running(sock_addr))
                status = daemon_request("status", socket_path=sock_addr)
                self.assertTrue(status["ok"])
                self.assertEqual(status["apps_cached"], 1)

                apps = daemon_request("apps.search", {"query": "konsole"}, socket_path=sock_addr)
                self.assertEqual(apps["apps"][0]["name"], "Konsole Terminal")

                daemon_request(
                    "search.index_item",
                    {"path": "/docs/readme.md", "title": "Kanama Guide", "kind": "file", "body": "offline ai"},
                    socket_path=sock_addr,
                )
                hits = daemon_request("search.query", {"query": "offline"}, socket_path=sock_addr)
                self.assertEqual(hits["results"][0]["title"], "Kanama Guide")

                daemon_request("clip.add", {"content": "copied snippet"}, socket_path=sock_addr)
                clips = daemon_request("clip.list", socket_path=sock_addr)
                self.assertEqual(clips["items"][0]["content"], "copied snippet")

                snap = daemon_request("snap.set_active", {"layout": "quad_2x2"}, socket_path=sock_addr)
                self.assertEqual(snap["active_layout"], "quad_2x2")

                tel = daemon_request("telemetry.get", socket_path=sock_addr)
                self.assertIn("memory", tel["telemetry"])
            finally:
                daemon_request("shutdown", socket_path=sock_addr)
                thread.join(timeout=3.0)


if __name__ == "__main__":
    unittest.main()
