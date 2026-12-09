# Building Kanama OS in a Linux VM

Because `live-build` uses `chroot`, `debootstrap`, and `mksquashfs`, the `.iso` build must run on Linux (a **Debian 12/13 VM** with 4+ GB RAM and 40+ GB free disk is recommended).

## 1. Install Build Dependencies
```bash
sudo apt update
sudo apt install -y live-build debootstrap squashfs-tools xorriso \
    qemu-system-x86 ovmf python3 git
```

## 2. Copy or Clone the Repo into the VM
Keep the project on the Linux filesystem (e.g., `~/kanama-os`).

## 3. Build the ISO
```bash
cd ~/kanama-os
./scripts/build.sh
```
This runs `python3 scripts/validate.py`, cleans old build state, configures `live-build`, and outputs `kanama-os-amd64.hybrid.iso`.

## 4. Test in QEMU
```bash
./scripts/test-qemu-bios.sh
./scripts/test-qemu-uefi.sh
```

## 5. Flash to USB
Use **Rufus (DD mode)** or **balenaEtcher** on Windows, or `dd` on Linux:
```bash
sudo dd if=kanama-os-amd64.hybrid.iso of=/dev/sdX bs=4M status=progress
```
