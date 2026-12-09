#!/usr/bin/env bash
set -euo pipefail

ISO="${1:-kanama-os-amd64.hybrid.iso}"
if [[ ! -f "$ISO" ]]; then
  echo "ERROR: ISO not found: $ISO" >&2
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
  -cdrom "$ISO" \
  -boot d
