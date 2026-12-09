#!/usr/bin/env bash
set -euo pipefail

ISO="${1:-kanama-os-amd64.hybrid.iso}"
if [[ ! -f "$ISO" ]]; then
  echo "ERROR: ISO not found: $ISO" >&2
  exit 1
fi

OVMF_PATH=""
for candidate in /usr/share/ovmf/OVMF.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/OVMF/OVMF_CODE_4M.fd; do
  if [[ -f "$candidate" ]]; then
    OVMF_PATH="$candidate"
    break
  fi
done

if [[ -z "$OVMF_PATH" ]]; then
  echo "ERROR: OVMF firmware not found. Install with: sudo apt install -y ovmf" >&2
  exit 1
fi

KVM_ARGS=()
if [[ -r /dev/kvm && -w /dev/kvm ]]; then
  KVM_ARGS=(-enable-kvm -cpu host)
fi

exec qemu-system-x86_64 \
  -m 4G \
  -smp 2 \
  "${KVM_ARGS[@]}" \
  -vga virtio \
  -bios "$OVMF_PATH" \
  -cdrom "$ISO" \
  -boot d
