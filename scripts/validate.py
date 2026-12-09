#!/usr/bin/env python3
"""Pre-flight validator for Kanama OS live-build configuration, scripts, and assets."""

from __future__ import annotations

import argparse
import py_compile
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    ".gitattributes",
    ".gitignore",
    "README.md",
    "KANAMA_OS_MASTER_PLAN.md",
    "auto/config",
    "auto/build",
    "auto/clean",
    "branding/kanama-logo.svg",
    "branding/kanama-logo.png",
    "config/package-lists/kanama-base.list.chroot",
    "config/package-lists/kanama-desktop.list.chroot",
    "config/package-lists/kanama-apps.list.chroot",
    "config/hooks/live/0100-kanama-branding.hook.chroot",
    "config/hooks/live/0200-kanama-system.hook.chroot",
    "config/hooks/live/0300-kanama-plymouth.hook.chroot",
    "config/includes.chroot/etc/calamares/branding/kanama/branding.desc",
    "config/includes.chroot/etc/calamares/branding/kanama/show.qml",
    "config/includes.chroot/etc/calamares/branding/kanama/kanama-logo.png",
    "config/includes.chroot/etc/calamares/branding/kanama/kanama-welcome.png",
    "config/includes.chroot/etc/calamares/modules/partition.conf",
    "config/includes.chroot/etc/calamares/modules/mount.conf",
    "config/includes.chroot/etc/calamares/modules/shellprocess-kanama.conf",
    "config/includes.chroot/etc/sddm.conf.d/kanama.conf",
    "config/includes.chroot/usr/share/sddm/themes/breeze/theme.conf.user",
    "config/includes.chroot/usr/share/backgrounds/kanama/kanama-dark.png",
    "config/includes.chroot/usr/share/plymouth/themes/kanama/kanama.plymouth",
    "config/includes.chroot/usr/share/plymouth/themes/kanama/kanama.script",
    "config/includes.chroot/usr/share/plymouth/themes/kanama/kanama-logo.png",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/__init__.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/config.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/sys.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/telemetry.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/polkit.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/ipc.py",
    "config/includes.chroot/usr/lib/python3/dist-packages/kanama.pth",
    "config/includes.chroot/usr/share/polkit-1/actions/org.kanama.os.policy",
    "config/includes.chroot/etc/systemd/user/kanama-daemon.service",
    "config/includes.chroot/etc/systemd/user/kanama-indexer.service",
    "config/includes.chroot/etc/systemd/user/kanama-vault-autolock.service",
    "config/includes.chroot/etc/systemd/system/kanama-snapshot-timer.service",
    "config/includes.chroot/etc/systemd/system/kanama-snapshot-timer.timer",
    "config/includes.chroot/etc/default/earlyoom",
    "config/includes.chroot/etc/sysctl.d/98-kanama-zerolag.conf",
    "config/includes.chroot/etc/pipewire/pipewire.conf.d/99-kanama-rt.conf",
    "config/includes.chroot/etc/security/limits.d/99-kanama-rt.conf",
    "config/includes.chroot/usr/local/bin/kanama-daemon",
    "config/includes.chroot/usr/local/bin/kanama-island",
    "config/includes.chroot/usr/local/bin/kanama-snapzones",
    "config/includes.chroot/usr/local/bin/kanama-canvas",
    "config/includes.chroot/usr/local/bin/kanama-workspace",
    "config/includes.chroot/usr/local/bin/kanama-clip",
    "config/includes.chroot/usr/local/bin/kanama-convert",
    "config/includes.chroot/usr/local/bin/kanama-capture",
    "config/includes.chroot/usr/local/bin/kanama-welcome",
    "config/includes.chroot/usr/local/bin/kanama-first-login",
    "config/includes.chroot/usr/local/bin/kanama-doctor",
    "config/includes.chroot/usr/local/bin/kanama-ai",
    "config/includes.chroot/usr/local/bin/kanama-automate",
    "config/includes.chroot/usr/local/bin/kanama-hub",
    "config/includes.chroot/usr/local/bin/kanama-mode",
    "config/includes.chroot/usr/local/bin/kanama-search",
    "config/includes.chroot/usr/local/bin/kanama-voice",
    "config/includes.chroot/usr/local/bin/kanama-captions",
    "config/includes.chroot/usr/local/bin/kanama-layout",
    "config/includes.chroot/usr/local/bin/kanama-addons",
    "config/includes.chroot/usr/local/bin/kanama-shield",
    "config/includes.chroot/usr/local/bin/kanama-vault",
    "config/includes.chroot/usr/local/bin/kanama-timevault",
    "config/includes.chroot/usr/local/bin/kanama-monitor",
    "config/includes.chroot/usr/local/bin/kanama-sandbox",
    "config/includes.chroot/usr/local/bin/kanama-updater",
    "config/includes.chroot/usr/local/bin/kanama-netguard",
    "config/includes.chroot/usr/local/bin/kanama-power",
    "config/includes.chroot/usr/local/bin/kanama-drop",
    "config/includes.chroot/usr/local/bin/kanama-gaming",
    "config/includes.chroot/usr/local/bin/kanama-control",
    "config/includes.chroot/usr/local/sbin/kanama-post-install",
    "config/includes.chroot/usr/local/share/kanama/SpatialHub.qml",
    "config/includes.chroot/usr/share/plasma/look-and-feel/org.kanama.desktop/metadata.json",
    "config/includes.chroot/usr/share/plasma/look-and-feel/org.kanama.desktop/contents/defaults",
    "config/includes.chroot/etc/apt/apt.conf.d/50kanama-unattended",
    "config/includes.chroot/etc/apt/apt.conf.d/80kanama-snapshot",
    "config/includes.chroot/etc/sysctl.d/99-kanama-hardening.conf",
    "config/includes.chroot/etc/NetworkManager/conf.d/kanama-privacy.conf",
    "config/includes.chroot/etc/systemd/resolved.conf.d/kanama-dns.conf",
    "config/includes.chroot/etc/profile.d/kanama-wayland.sh",
    "config/includes.chroot/etc/default/zramswap",
    "config/includes.chroot/etc/skel/.config/kcminputrc",
    "config/includes.chroot/etc/skel/.config/kglobalshortcutsrc",
    ".github/workflows/ci.yml",
    "scripts/build.sh",
    "scripts/test-qemu-bios.sh",
    "scripts/test-qemu-uefi.sh",
    "docs/BUILD_IN_VM.md",
    "docs/QA_CHECKLIST.md",
]

PYTHON_SCRIPTS = [
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/__init__.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/config.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/sys.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/telemetry.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/polkit.py",
    "config/includes.chroot/usr/local/lib/kanama/kanama_core/ipc.py",
    "config/includes.chroot/usr/local/bin/kanama-daemon",
    "config/includes.chroot/usr/local/bin/kanama-island",
    "config/includes.chroot/usr/local/bin/kanama-snapzones",
    "config/includes.chroot/usr/local/bin/kanama-canvas",
    "config/includes.chroot/usr/local/bin/kanama-workspace",
    "config/includes.chroot/usr/local/bin/kanama-clip",
    "config/includes.chroot/usr/local/bin/kanama-convert",
    "config/includes.chroot/usr/local/bin/kanama-capture",
    "config/includes.chroot/usr/local/bin/kanama-welcome",
    "config/includes.chroot/usr/local/bin/kanama-doctor",
    "config/includes.chroot/usr/local/bin/kanama-ai",
    "config/includes.chroot/usr/local/bin/kanama-automate",
    "config/includes.chroot/usr/local/bin/kanama-hub",
    "config/includes.chroot/usr/local/bin/kanama-mode",
    "config/includes.chroot/usr/local/bin/kanama-search",
    "config/includes.chroot/usr/local/bin/kanama-voice",
    "config/includes.chroot/usr/local/bin/kanama-captions",
    "config/includes.chroot/usr/local/bin/kanama-layout",
    "config/includes.chroot/usr/local/bin/kanama-shield",
    "config/includes.chroot/usr/local/bin/kanama-vault",
    "config/includes.chroot/usr/local/bin/kanama-timevault",
    "config/includes.chroot/usr/local/bin/kanama-monitor",
    "config/includes.chroot/usr/local/bin/kanama-sandbox",
    "config/includes.chroot/usr/local/bin/kanama-updater",
    "config/includes.chroot/usr/local/bin/kanama-netguard",
    "config/includes.chroot/usr/local/bin/kanama-power",
    "config/includes.chroot/usr/local/bin/kanama-drop",
    "config/includes.chroot/usr/local/bin/kanama-gaming",
    "config/includes.chroot/usr/local/bin/kanama-control",
    "scripts/validate.py",
    "scripts/generate_assets.py",
]


def linux_script_paths() -> list[Path]:
    paths: list[Path] = []
    for rel in ("auto/config", "auto/build", "auto/clean"):
        p = ROOT / rel
        if p.exists():
            paths.append(p)
    paths.extend(sorted((ROOT / "scripts").glob("*.sh")))
    hooks_dir = ROOT / "config" / "hooks"
    if hooks_dir.exists():
        for ext in ("*.hook.chroot", "*.hook.binary"):
            paths.extend(sorted(hooks_dir.rglob(ext)))
    for rel in (
        "config/includes.chroot/usr/local/bin/kanama-daemon",
        "config/includes.chroot/usr/local/bin/kanama-island",
        "config/includes.chroot/usr/local/bin/kanama-snapzones",
        "config/includes.chroot/usr/local/bin/kanama-canvas",
        "config/includes.chroot/usr/local/bin/kanama-workspace",
        "config/includes.chroot/usr/local/bin/kanama-clip",
        "config/includes.chroot/usr/local/bin/kanama-convert",
        "config/includes.chroot/usr/local/bin/kanama-capture",
        "config/includes.chroot/usr/local/bin/kanama-welcome",
        "config/includes.chroot/usr/local/bin/kanama-first-login",
        "config/includes.chroot/usr/local/bin/kanama-doctor",
        "config/includes.chroot/usr/local/bin/kanama-ai",
        "config/includes.chroot/usr/local/bin/kanama-automate",
        "config/includes.chroot/usr/local/bin/kanama-hub",
        "config/includes.chroot/usr/local/bin/kanama-mode",
        "config/includes.chroot/usr/local/bin/kanama-search",
        "config/includes.chroot/usr/local/bin/kanama-voice",
        "config/includes.chroot/usr/local/bin/kanama-captions",
        "config/includes.chroot/usr/local/bin/kanama-layout",
        "config/includes.chroot/usr/local/bin/kanama-addons",
        "config/includes.chroot/usr/local/bin/kanama-shield",
        "config/includes.chroot/usr/local/bin/kanama-vault",
        "config/includes.chroot/usr/local/bin/kanama-timevault",
        "config/includes.chroot/usr/local/bin/kanama-monitor",
        "config/includes.chroot/usr/local/bin/kanama-sandbox",
        "config/includes.chroot/usr/local/bin/kanama-updater",
        "config/includes.chroot/usr/local/bin/kanama-netguard",
        "config/includes.chroot/usr/local/bin/kanama-power",
        "config/includes.chroot/usr/local/bin/kanama-drop",
        "config/includes.chroot/usr/local/bin/kanama-gaming",
        "config/includes.chroot/usr/local/bin/kanama-control",
        "config/includes.chroot/usr/local/sbin/kanama-post-install",
        "config/includes.chroot/etc/profile.d/kanama-wayland.sh",
    ):
        p = ROOT / rel
        if p.exists():
            paths.append(p)
    return paths


def lf_check_paths() -> list[Path]:
    paths = linux_script_paths()
    pkg_dir = ROOT / "config" / "package-lists"
    if pkg_dir.exists():
        paths.extend(sorted(pkg_dir.glob("*.list.chroot")))
    inc_dir = ROOT / "config" / "includes.chroot"
    if inc_dir.exists():
        for ext in ("*.desktop", "*.conf", "*.desc", "*.plymouth", "*.script", "*.qml", "*.service", "*.timer", "*.policy"):
            paths.extend(sorted(p for p in inc_dir.rglob(ext) if p.is_file()))
        for skel_name in ("kdeglobals", "kwinrc", "krunnerrc", "kcminputrc", "kglobalshortcutsrc"):
            p = inc_dir / "etc" / "skel" / ".config" / skel_name
            if p.exists():
                paths.append(p)
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Kanama OS repo.")
    parser.add_argument(
        "--fix-lf",
        action="store_true",
        help="Convert CRLF to LF in Linux scripts and configs.",
    )
    args = parser.parse_args()

    errors: list[str] = []

    for rel in REQUIRED_FILES:
        if not (ROOT / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    for path in lf_check_paths():
        raw = path.read_bytes()
        rel = path.relative_to(ROOT)
        if b"\r\n" in raw:
            if args.fix_lf:
                path.write_bytes(raw.replace(b"\r\n", b"\n"))
                print(f"Fixed CRLF -> LF: {rel}")
            else:
                errors.append(f"CRLF line endings in Linux file: {rel}")

    for script in linux_script_paths():
        raw = script.read_bytes()
        if not raw.startswith(b"#!"):
            errors.append(f"Missing shebang (#!) in: {script.relative_to(ROOT)}")

    for rel in PYTHON_SCRIPTS:
        p = ROOT / rel
        if p.is_file():
            try:
                py_compile.compile(str(p), doraise=True)
            except py_compile.PyCompileError as exc:
                errors.append(f"Python syntax error in {rel}: {exc}")

    for desktop in (p for p in (ROOT / "config" / "includes.chroot").rglob("*.desktop") if p.is_file()):
        text = desktop.read_text(encoding="utf-8")
        for key in ("[Desktop Entry]", "Type=", "Name=", "Exec="):
            if key not in text:
                errors.append(f"Invalid .desktop file ({key} missing): {desktop.relative_to(ROOT)}")

    policy = ROOT / "config" / "includes.chroot" / "usr" / "share" / "polkit-1" / "actions" / "org.kanama.os.policy"
    if policy.is_file():
        try:
            ET.parse(policy)
        except ET.ParseError as exc:
            errors.append(f"Invalid PolicyKit XML in org.kanama.os.policy: {exc}")

    for qml in (p for p in (ROOT / "config" / "includes.chroot").rglob("*.qml") if p.is_file()):
        qtext = qml.read_text(encoding="utf-8")
        if qtext.count("{") != qtext.count("}"):
            errors.append(f"Unbalanced braces in QML file: {qml.relative_to(ROOT)}")

    if errors:
        print("Validation FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("Validation PASSED: all required files, configs, shebangs, LF endings, and Python syntax verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
