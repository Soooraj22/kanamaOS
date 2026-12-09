# Kanama OS — QA Checklist

## Boot & Splash
- [ ] Boots in QEMU BIOS (`./scripts/test-qemu-bios.sh`)
- [ ] Boots in QEMU UEFI (`./scripts/test-qemu-uefi.sh`)
- [ ] Boots from USB on real hardware
- [ ] Plymouth boot splash shows the Kanama OS logo

## Desktop & UX
- [ ] SDDM login screen uses the Kanama dark background
- [ ] KDE Plasma 6 launches in Wayland session
- [ ] Kanama Welcome Wizard opens on first login
- [ ] Light / Dark mode toggle works cleanly

## Daily-Driver Features
- [ ] `kanama-doctor` reports healthy disk, UFW firewall active, Flathub configured, 0 failed units
- [ ] PipeWire audio playback & volume control work
- [ ] Wi-Fi, Bluetooth, and printer detection work
- [ ] Plasma Discover installs a Flatpak app (e.g., Bottles) without using the terminal
- [ ] KDE Connect pairs with a phone

## Installer & Rollback
- [ ] Calamares shows Kanama branding and defaults to Btrfs (`@`, `@home`)
- [ ] Installed system boots cleanly
- [ ] Timeshift creates & restores a Btrfs snapshot
