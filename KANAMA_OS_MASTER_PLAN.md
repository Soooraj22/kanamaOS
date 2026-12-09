# Kanama OS — Final Master Plan (Daily-Driver Edition)

> **Vision:** A fast, unbreakable, UX-first desktop operating system built for everyday work, creativity, and development—combining modern visual polish, instant system rollback, zero-terminal app management, seamless phone sync, and optional offline AI.

---

## 1. Core Architecture

| Layer | Choice | Why |
|---|---|---|
| **Base** | Debian Stable (`trixie`, amd64) | Rock-solid stability, huge hardware/package support, zero forced telemetry |
| **Desktop** | **KDE Plasma 6 (Wayland)** | Smooth animations, fractional scaling, touchpad gestures, modern blur/glass UI, deeply customizable |
| **Audio** | **PipeWire** | Low-latency, Bluetooth-friendly modern audio stack |
| **Filesystem** | **Btrfs (`@`, `@home`) + Snapper/Timeshift** | Instant copy-on-write snapshots before updates; 10-second rollback from the boot menu |
| **App Delivery** | **Flatpak (Flathub) + APT** | Sandboxed, up-to-date daily apps with zero terminal required |
| **Installer** | **Calamares** | Clean graphical installer with Btrfs subvolume layout & optional disk encryption |
| **Build System** | **Debian `live-build`** | 100% plain-text, reproducible, version-controlled ISO builds |

---

## 2. Standout UX & Advanced Features

1. **Kanama Glass & Motion UI**
   - Unified typography (`Inter` / `Noto Sans` + `JetBrains Mono`), custom icon/cursor theme, adaptive Light/Dark mode, smooth Wayland window transitions, and choice of **Modern Dock** or **Classic Taskbar** layout.
2. **Unbreakable Rollback Engine**
   - Automated pre-update Btrfs snapshots. If an update or user tweak ever breaks something, reboot and select a working snapshot directly from GRUB.
3. **Kanama Welcome & Setup Wizard (First-Boot App)**
   - Guides new users through: Theme (Light/Dark), Layout (Dock/Taskbar), App Bundles (Everyday, Creator, Developer, Gaming), Phone Sync QR pairing, and Local AI setup.
4. **Kanama Command & Local AI (`Alt+Space` / `Super`)**
   - Instant universal search for apps, files, settings, math, and unit conversions (powered by KRunner), plus an optional **100% offline Local AI assistant** (Ollama-backed) for summarizing, writing, and troubleshooting without cloud tracking.
5. **Zero-Friction Compatibility**
   - **Phone Bridge:** Pre-configured `KDE Connect` (notifications, shared clipboard, wireless file drop, remote input).
   - **Windows App Bridge:** `Bottles` pre-installed for running `.exe` apps cleanly in isolated prefixes.
   - **Hardware Ready:** `non-free-firmware`, Bluetooth, PipeWire, CUPS printing GUI, and media codecs enabled out of the box.
6. **Privacy & Security by Default**
   - `ufw` firewall enabled, sandboxed Flatpak apps, optional LUKS full-disk encryption in Calamares, zero background telemetry.

---

## 3. Build & Quality-Gate Phases

| Phase | Goal | Quality Gate (Must Pass Before Moving On) |
|---|---|---|
| **0. Repo & Tooling** | Repo skeleton, `.gitattributes` (LF enforcement), `validate.py` | `python scripts/validate.py` passes with 0 errors |
| **1. Vanilla Bootable ISO** | Minimal Debian + `live-build` ISO (`auto/config`) | Builds cleanly on Linux; boots in QEMU BIOS & UEFI |
| **2. Modern Desktop Core** | KDE Plasma 6 (Wayland), PipeWire, NetworkManager, Flatpak | Desktop boots to login & Wayland session smoothly |
| **3. Daily-Driver Apps & Compat** | Browser, LibreOffice, KDE Connect, Bottles, codecs, printing, firmware | Every core app launches; audio, Wi-Fi, and Flatpak work |
| **4. Unbreakable System & Installer** | Calamares + Btrfs subvolumes + Timeshift/Snapper + `ufw` | Installs to blank virtual disk, creates snapshot, boots & rolls back |
| **5. Kanama UX & Branding** | Plymouth splash, GRUB theme, SDDM login, `/etc/skel` presets, Welcome Wizard, Local AI toggle | First-boot Welcome Wizard runs; Light/Dark & Dock/Taskbar switch cleanly |
| **6. Hardware & Daily-Driver QA** | Test on real laptops/desktops (Wi-Fi, sleep/wake, battery, Bluetooth, HDMI, Secure Boot) | Full QA checklist passes with 0 blockers |

---

## 4. Environment Requirement

- Authoring & validation (`validate.py`, Python apps, configs, Git) works directly on **Windows** or **Linux**.
- Compiling the bootable `.iso` (`lb build`) **must run on Linux** (recommended: a **Debian 12/13 VM** with 4+ GB RAM and 40 GB disk, or WSL2 Debian inside the Linux filesystem).
