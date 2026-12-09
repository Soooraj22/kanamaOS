#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "ERROR: Kanama OS ISO builds must run on Linux (Debian/Ubuntu VM)." >&2
  exit 1
fi

for cmd in lb debootstrap mksquashfs xorriso python3; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Missing dependency: $cmd"
    echo "Install build dependencies with:"
    echo "  sudo apt update && sudo apt install -y live-build debootstrap squashfs-tools xorriso qemu-system-x86 ovmf python3"
    exit 1
  fi
done

echo "==> Running pre-flight validation..."
python3 scripts/validate.py

echo "==> Ensuring executable permissions on auto/ and hooks..."
chmod +x auto/config auto/build auto/clean
find config/hooks -type f \( -name "*.hook.chroot" -o -name "*.hook.binary" \) -exec chmod +x {} + 2>/dev/null || true

echo "==> Cleaning previous build artifacts..."
sudo lb clean

echo "==> Configuring live-build..."
lb config

echo "==> Building Kanama OS ISO..."
sudo lb build

echo "==> Build complete:"
ls -lh kanama-os-*.iso 2>/dev/null || true
