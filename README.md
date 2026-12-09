# Kanama OS

A fast, unbreakable, UX-first daily-driver operating system built on Debian (`trixie`) with `live-build`, KDE Plasma 6 (Wayland), Btrfs snapshot rollbacks, Flatpak, and Calamares.

See [KANAMA_OS_MASTER_PLAN.md](KANAMA_OS_MASTER_PLAN.md) for the full architecture and roadmap.

## Quick Start (Linux Build Host)

1. Validate configs and scripts (works on Windows or Linux):
   ```bash
   python3 scripts/validate.py
   ```
2. Build the ISO (Debian/Ubuntu VM, 4+ GB RAM, 40+ GB free disk):
   ```bash
   ./scripts/build.sh
   ```
3. Test in QEMU:
   ```bash
   ./scripts/test-qemu-bios.sh
   ./scripts/test-qemu-uefi.sh
   ```
