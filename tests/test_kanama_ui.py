"""Unit tests for Kanama OS UI, Layout, and Multitasking tools."""

from __future__ import annotations

import importlib.machinery
import importlib.util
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

from kanama_core import CommandResult, load_json  # noqa: E402


def load_tool(name: str, bin_name: str):
    path = ROOT / "config" / "includes.chroot" / "usr" / "local" / "bin" / bin_name
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    assert spec is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


kanama_layout = load_tool("kanama_layout", "kanama-layout")
kanama_island = load_tool("kanama_island", "kanama-island")
kanama_snapzones = load_tool("kanama_snapzones", "kanama-snapzones")
kanama_canvas = load_tool("kanama_canvas", "kanama-canvas")
kanama_workspace = load_tool("kanama_workspace", "kanama-workspace")
kanama_clip = load_tool("kanama_clip", "kanama-clip")
kanama_convert = load_tool("kanama_convert", "kanama-convert")
kanama_capture = load_tool("kanama_capture", "kanama-capture")
kanama_mode = load_tool("kanama_mode", "kanama-mode")
kanama_control = load_tool("kanama_control", "kanama-control")
kanama_welcome = load_tool("kanama_welcome", "kanama-welcome")
kanama_hub = load_tool("kanama_hub", "kanama-hub")


class KanamaLayoutAuraTests(unittest.TestCase):
    def test_apply_layout_persists_and_writes_tokens(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_CONFIG_HOME": tmp}
            fake_ok = CommandResult(cmd=["qdbus6"], returncode=0, stdout="", stderr="")
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_layout, "which_any", return_value="/usr/bin/qdbus6"), \
                 mock.patch.object(kanama_layout, "run_cmd", return_value=fake_ok):
                res = kanama_layout.apply_layout("ultrawide")
                self.assertEqual(res["layout"], "ultrawide")
                self.assertTrue(res["plasma_applied"])
                self.assertEqual(res["snap_default"], "ultrawide_25_50_25")
                tokens = load_json(kanama_layout.tokens_path())
                self.assertEqual(tokens["layout"], "ultrawide")

    def test_apply_theme_and_wallpaper_accent_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_CONFIG_HOME": tmp}
            wp = Path(tmp) / "wall.png"
            wp.write_bytes(b"\x10\x80\xff" * 64)
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_layout, "which_any", return_value=None):
                res = kanama_layout.apply_theme("midnight-oled", wallpaper_path=wp)
                self.assertEqual(res["theme"], "midnight-oled")
                self.assertRegex(res["accent"], r"^#[0-9A-F]{6}$")
                tokens = load_json(kanama_layout.tokens_path())
                self.assertEqual(tokens["bg_primary"], "#000000")
                self.assertEqual(tokens["accent"], res["accent"])


class KanamaIslandTests(unittest.TestCase):
    def test_timer_notification_transfer_and_ai_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_CONFIG_HOME": tmp}
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_island, "which_any", return_value=None):
                kanama_island.start_timer(15, label="Deep Work")
                kanama_island.push_notification("Build Ready", detail="ISO verified", duration_s=10)
                kanama_island.set_ai_voice_state("listening", "Voice")
                kanama_island.set_transfer_progress("notes.zip", 65)

                snap = kanama_island.get_island_snapshot()
                self.assertTrue(snap["timer"]["active"])
                self.assertEqual(snap["timer"]["label"], "Deep Work")
                self.assertGreater(snap["timer"]["remaining_s"], 800)
                self.assertEqual(snap["notification"]["title"], "Build Ready")
                self.assertEqual(snap["ai_voice"]["state"], "listening")
                self.assertTrue(snap["transfer"]["active"])
                self.assertEqual(snap["transfer"]["percent"], 65)

                kanama_island.stop_timer()
                snap2 = kanama_island.get_island_snapshot()
                self.assertFalse(snap2["timer"]["active"])

    def test_privacy_leds_detects_running_mic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            asound = Path(tmp) / "asound"
            sub = asound / "card0" / "pcm0c" / "sub0"
            sub.mkdir(parents=True)
            (sub / "status").write_text("state: RUNNING\n", encoding="utf-8")
            env = {"XDG_CONFIG_HOME": tmp}
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_island, "which_any", return_value=None):
                leds = kanama_island.detect_privacy_leds(proc_asound=asound)
                self.assertTrue(leds["mic"])
                self.assertFalse(leds["camera"])


class KanamaSnapZonesTests(unittest.TestCase):
    def test_zone_geometry_for_presets(self) -> None:
        zones_50 = kanama_snapzones.compute_zone_rects("50_50", screen_w=1920, screen_h=1080, gap=10)
        self.assertEqual(len(zones_50), 2)
        self.assertEqual(zones_50[0]["x"], 10)
        self.assertEqual(zones_50[0]["width"], 940)
        self.assertEqual(zones_50[1]["x"], 970)

        uw = kanama_snapzones.compute_zone_rects("ultrawide_25_50_25", screen_w=3440, screen_h=1440, gap=0)
        self.assertEqual([z["width"] for z in uw], [860, 1720, 860])

        quad = kanama_snapzones.compute_zone_rects("quad_2x2", screen_w=2000, screen_h=1000, gap=0)
        self.assertEqual(len(quad), 4)

    def test_edge_cursor_detection_and_smart_pair(self) -> None:
        hit = kanama_snapzones.detect_zone_for_cursor(5, 500, layout_id="50_50", screen_w=1920, screen_h=1080)
        self.assertIsNotNone(hit)
        self.assertEqual(hit["id"], "left")

        miss = kanama_snapzones.detect_zone_for_cursor(960, 540, layout_id="50_50", screen_w=1920, screen_h=1080)
        self.assertIsNone(miss)

        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_snapzones, "daemon_request", return_value={"ok": False}):
                pair = kanama_snapzones.smart_pair_candidates("left", layout_id="50_50")
                self.assertEqual(pair["opposite_zone"]["id"], "right")
                self.assertGreaterEqual(len(pair["candidates"]), 1)


class KanamaCanvasTests(unittest.TestCase):
    def test_project_tabs_split_and_tear_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                proj = kanama_canvas.create_project("Dev Studio")
                self.assertEqual(proj["name"], "Dev Studio")
                self.assertIn("Dev-Studio", kanama_canvas.list_projects())

                added = kanama_canvas.add_tab("Dev Studio", kind="files", title="Repo", target="/srv/repo")
                self.assertEqual(added["tab"]["kind"], "files")

                split_res = kanama_canvas.split_pane("Dev Studio", "pane-main", orientation="horizontal")
                new_pane_id = split_res["new_pane_id"]
                reloaded = kanama_canvas.load_project("Dev Studio")
                self.assertEqual(reloaded["layout"]["type"], "split")
                self.assertEqual(reloaded["layout"]["orientation"], "horizontal")
                self.assertEqual(len(reloaded["layout"]["children"]), 2)

                tab_to_tear = reloaded["layout"]["children"][1]["tabs"][0]["id"]
                torn = kanama_canvas.tear_out_tab("Dev Studio", new_pane_id, tab_to_tear)
                self.assertEqual(torn["torn_out"]["id"], tab_to_tear)


class KanamaWorkspaceTests(unittest.TestCase):
    def test_save_and_activate_workspace_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_workspace, "_run_kanama_tool", return_value={"ok": True}) as tool_mock:
                saved = kanama_workspace.save_profile(
                    "research",
                    mode="focus",
                    layout="ultrawide",
                    snap_layout="thirds",
                    apps=["konsole"],
                    dnd=True,
                )
                self.assertEqual(saved["saved"], "research")

                res = kanama_workspace.activate_profile("dev-studio", launch_apps=False)
                self.assertEqual(res["active_profile"], "dev-studio")
                self.assertEqual(tool_mock.call_count, 3)

                listed = kanama_workspace.list_profiles()
                self.assertEqual(listed["active_profile"], "dev-studio")
                self.assertIn("research", listed["profiles"])


class KanamaClipTests(unittest.TestCase):
    def test_clip_classification_pin_search_and_plain_paste(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_clip, "daemon_request", return_value={"ok": False}):
                c_item = kanama_clip.add_clip("#38BDF8", pinned=True)
                self.assertEqual(c_item["kind"], "color")
                img_item = kanama_clip.add_clip("/home/user/Pictures/shot.png")
                self.assertEqual(img_item["kind"], "image")
                txt_item = kanama_clip.add_clip("kanama secret snippet")
                self.assertEqual(txt_item["kind"], "text")

                found = kanama_clip.list_clips(query="secret")
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["id"], txt_item["id"])

                removed = kanama_clip.clear_clips(keep_pinned=True)
                self.assertEqual(removed, 2)
                remaining = kanama_clip.list_clips()
                self.assertEqual(len(remaining), 1)
                self.assertEqual(remaining[0]["content"], "#38BDF8")

                with mock.patch.object(kanama_clip, "copy_plain_text", return_value=(True, "wl-copy")) as cp:
                    pasted = kanama_clip.paste_clip_by_id(c_item["id"])
                    self.assertTrue(pasted["copied"])
                    cp.assert_called_once_with("#38BDF8")


class KanamaConvertTests(unittest.TestCase):
    def test_quicklook_markdown_and_media_convert_and_pdf_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            md = tmp_path / "notes.md"
            md.write_text("# Kanama\nLine 2\n", encoding="utf-8")
            prev = kanama_convert.quicklook_preview(md)
            self.assertEqual(prev["kind"], "markdown")
            self.assertIn("# Kanama", prev["preview"])

            vid = tmp_path / "clip.mp4"
            vid.write_bytes(b"fake-mp4")
            fake_ok = CommandResult(cmd=["ffmpeg"], returncode=0, stdout="", stderr="")
            with mock.patch.object(kanama_convert, "which_any", return_value="/usr/bin/ffmpeg"), \
                 mock.patch.object(kanama_convert, "run_cmd", return_value=fake_ok) as run_mock:
                conv = kanama_convert.convert_file(vid, "mp3")
                self.assertTrue(conv["ok"])
                self.assertTrue(conv["output"].endswith("clip.mp3"))
                self.assertIn("-vn", run_mock.call_args.args[0])

            p1 = tmp_path / "a.pdf"
            p2 = tmp_path / "b.pdf"
            p1.write_bytes(b"%PDF-1.4")
            p2.write_bytes(b"%PDF-1.4")
            with mock.patch.object(kanama_convert, "which_any", return_value="/usr/bin/pdfunite"), \
                 mock.patch.object(kanama_convert, "run_cmd", return_value=fake_ok):
                merged = kanama_convert.merge_pdfs(tmp_path / "out.pdf", [p1, p2])
                self.assertTrue(merged["ok"])
                self.assertEqual(merged["backend"], "pdfunite")


class KanamaCaptureTests(unittest.TestCase):
    def test_screenshot_recording_lifecycle_and_gif_export(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            env = {"XDG_CACHE_HOME": tmp, "XDG_CONFIG_HOME": tmp}
            fake_ok = CommandResult(cmd=["spectacle"], returncode=0, stdout="", stderr="")
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_capture, "which_any", return_value="/usr/bin/spectacle"), \
                 mock.patch.object(kanama_capture, "run_cmd", return_value=fake_ok):
                shot = kanama_capture.take_screenshot("region", output=tmp_path / "shot.png")
                self.assertTrue(shot["ok"])
                self.assertEqual(shot["backend"], "spectacle")

            fake_proc = mock.MagicMock(pid=4242)
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_capture, "which_any", return_value="/usr/bin/wf-recorder"), \
                 mock.patch.object(kanama_capture.subprocess, "Popen", return_value=fake_proc), \
                 mock.patch.object(kanama_capture.os, "kill"):
                started = kanama_capture.start_recording(fps=60, with_audio=True, output=tmp_path / "rec.mp4")
                self.assertTrue(started["ok"])
                self.assertEqual(started["fps"], 60)
                self.assertEqual(started["backend"], "wf-recorder")
                island = load_json(tmp_path / "kanama" / "island-state.json")
                self.assertTrue(island["screen_share_active"])

                stopped = kanama_capture.stop_recording()
                self.assertTrue(stopped["ok"])
                self.assertFalse(stopped["recording"])
                island2 = load_json(tmp_path / "kanama" / "island-state.json")
                self.assertFalse(island2["screen_share_active"])

            mp4 = tmp_path / "rec.mp4"
            mp4.write_bytes(b"fake-video")
            with mock.patch.object(kanama_capture, "which_any", return_value="/usr/bin/ffmpeg"), \
                 mock.patch.object(kanama_capture, "run_cmd", return_value=fake_ok):
                gif = kanama_capture.export_gif(mp4)
                self.assertTrue(gif["ok"])
                self.assertTrue(gif["output"].endswith("rec.gif"))


class KanamaModeExtendedTests(unittest.TestCase):
    def test_night_light_pomodoro_and_soundscape_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            state_file = tmp_path / "kanama-mode.json"
            env = {"XDG_CONFIG_HOME": tmp, "XDG_CACHE_HOME": tmp}
            with mock.patch.dict(os.environ, env, clear=False), \
                 mock.patch.object(kanama_mode, "STATE_FILE", state_file), \
                 mock.patch.object(kanama_mode, "which_any", return_value=None):
                nl = kanama_mode.set_night_light(True, temperature=3800)
                self.assertTrue(nl["enabled"])
                self.assertEqual(nl["temperature"], 3800)

                pomo = kanama_mode.start_pomodoro(work_min=25, break_min=5)
                self.assertTrue(pomo["active"])
                island = load_json(tmp_path / "kanama" / "island-state.json")
                self.assertTrue(island["timer"]["active"])

                snd = kanama_mode.set_soundscape("rain")
                self.assertTrue(snd["active"])
                self.assertTrue(Path(snd["wav"]).is_file())

                off = kanama_mode.set_soundscape("off")
                self.assertFalse(off["active"])


class KanamaControlCenterTests(unittest.TestCase):
    def test_control_summary_and_clean_branding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_control, "daemon_request", return_value={"ok": False}):
                summary = kanama_control.collect_control_summary()
                self.assertEqual(summary["brand"], "Kanama OS")
                self.assertEqual(summary["title"], "Kanama Control Center")
                self.assertNotIn("2.0", summary["title"])
                self.assertEqual(
                    summary["sections"],
                    ["overview", "appearance", "ai", "security", "system", "continuity"],
                )


class KanamaWelcomeTests(unittest.TestCase):
    def test_onboarding_choices_and_first_login_script(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            done_flag = tmp_path / "welcome-done"
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_welcome, "DONE_FLAG", done_flag), \
                 mock.patch.object(kanama_welcome, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="ok", stderr="")):
                res = kanama_welcome.apply_onboarding_choices(theme="midnight-oled", layout="ultrawide")
                self.assertTrue(res["completed"])
                self.assertTrue(done_flag.is_file())
                st = kanama_welcome.onboarding_store().as_dict()
                self.assertEqual(st["theme"], "midnight-oled")
                self.assertEqual(st["layout"], "ultrawide")

        first_login = (ROOT / "config" / "includes.chroot" / "usr" / "local" / "bin" / "kanama-first-login").read_text(encoding="utf-8")
        self.assertIn("kanama-daemon.service", first_login)
        self.assertIn("kanama-indexer.service", first_login)

    def test_welcome_bundles_phone_sync_and_local_ai(self) -> None:
        bundles = {b["id"]: b for b in kanama_welcome.list_app_bundles()}
        self.assertEqual(set(bundles.keys()), {"everyday", "creator", "developer", "gaming"})
        plan = kanama_welcome.install_app_bundle("everyday", execute=False)
        self.assertTrue(plan["ok"])
        self.assertTrue(any("com.usebottles.bottles" in cmd for cmd in plan["commands"]))
        self.assertTrue(any("bottles" in cmd for cmd in plan["commands"]))

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            done_flag = tmp_path / "welcome-done"
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False), \
                 mock.patch.object(kanama_welcome, "DONE_FLAG", done_flag), \
                 mock.patch.object(kanama_welcome, "which_any", return_value=None), \
                 mock.patch.object(kanama_welcome, "run_cmd", return_value=CommandResult(cmd=["x"], returncode=0, stdout="ok", stderr="")):
                pair = kanama_welcome.pair_phone_sync(launch_app=False)
                self.assertIn("kdeconnect://pair/", pair["qr_payload"])

                res = kanama_welcome.apply_onboarding_choices(
                    theme="aura-dark",
                    layout="dock",
                    bundles=["everyday", "developer"],
                    enable_local_ai=True,
                    install_bundles=False,
                )
                self.assertEqual(res["bundles"], ["everyday", "developer"])
                self.assertTrue(res["local_ai"]["enabled"])
                st = kanama_welcome.onboarding_store().as_dict()
                self.assertEqual(st["bundles"], ["everyday", "developer"])
                self.assertTrue(st["local_ai_enabled"])


class KanamaHubAndThemeTests(unittest.TestCase):
    def test_hub_qml_bridge_and_fallback(self) -> None:
        qml_path = kanama_hub.resolve_qml_path()
        self.assertIsNotNone(qml_path)
        assert qml_path is not None
        self.assertEqual(qml_path.name, "SpatialHub.qml")

        with mock.patch.object(kanama_hub, "daemon_request", return_value={"ok": False}):
            bridge = kanama_hub.HubBridgeState()
            self.assertGreater(len(bridge.items), 0)
            bridge.filter("=2+2")
            self.assertEqual(bridge.instant_result, "= 4")
            with mock.patch.object(kanama_hub.subprocess, "Popen") as popen_mock:
                cmd = bridge.set_mode("focus")
                self.assertEqual(cmd, ["kanama-mode", "focus"])
                popen_mock.assert_called_once()

        with mock.patch.object(kanama_hub, "_launch_qml_gui", return_value=None), \
             mock.patch.object(kanama_hub, "_launch_widgets_gui", return_value=0) as widgets_mock:
            self.assertEqual(kanama_hub.launch_gui(), 0)
            widgets_mock.assert_called_once()

    def test_plasma6_look_and_feel_metadata(self) -> None:
        meta = load_json(
            ROOT / "config" / "includes.chroot" / "usr" / "share" / "plasma" / "look-and-feel" / "org.kanama.desktop" / "metadata.json"
        )
        self.assertEqual(meta["KPackageStructure"], "Plasma/LookAndFeel")
        self.assertEqual(meta["X-Plasma-API-Minimum-Version"], "6.0")
        self.assertNotIn("X-Plasma-API", meta)


if __name__ == "__main__":
    unittest.main()
