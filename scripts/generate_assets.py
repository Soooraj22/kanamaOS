#!/usr/bin/env python3
"""Generate original Kanama OS SVG and PNG branding assets (pure stdlib)."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)


def write_rgba_png(path: Path, width: int, height: int, rows: list[bytes]) -> None:
    """Write an RGBA PNG from a list of raw row bytearrays (4 * width each)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = b"".join(b"\x00" + r for r in rows)
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(raw, level=6))
        + _png_chunk(b"IEND", b"")
    )
    path.write_bytes(png)


def make_logo_png(path: Path, size: int = 256) -> None:
    """Render a crisp geometric Kanama emblem on a transparent background."""
    cx = cy = size / 2.0
    r_outer = size * 0.42
    r_inner = size * 0.22
    rows: list[bytes] = []

    for y in range(size):
        row = bytearray(size * 4)
        dy = y - cy
        for x in range(size):
            dx = x - cx
            dist = math.hypot(dx, dy)
            manh = abs(dx) + abs(dy)
            idx = x * 4

            # Outer rounded-circle ring + inner diamond accent
            if r_outer * 0.80 <= dist <= r_outer:
                t = (x + y) / (2.0 * size)
                row[idx] = int(56 * (1 - t) + 99 * t)      # R: cyan -> indigo
                row[idx + 1] = int(189 * (1 - t) + 102 * t)  # G
                row[idx + 2] = int(248 * (1 - t) + 241 * t)  # B
                row[idx + 3] = 255
            elif manh <= r_inner * 1.414:
                row[idx] = 248
                row[idx + 1] = 250
                row[idx + 2] = 252
                row[idx + 3] = 255
        rows.append(bytes(row))
    write_rgba_png(path, size, size, rows)


def make_gradient_png(path: Path, width: int, height: int) -> None:
    """Render a sleek dark slate-to-indigo wallpaper/banner with subtle radial glow."""
    cx, cy = width * 0.5, height * 0.42
    max_r = math.hypot(width * 0.5, height * 0.5)
    rows: list[bytes] = []

    for y in range(height):
        row = bytearray(width * 4)
        yf = y / max(1, height - 1)
        for x in range(width):
            xf = x / max(1, width - 1)
            d = math.hypot(x - cx, y - cy) / max_r
            glow = max(0.0, 1.0 - d * 1.35) ** 2

            r = min(255, int(11 + 14 * xf + 32 * glow))
            g = min(255, int(17 + 16 * yf + 68 * glow))
            b = min(255, int(32 + 28 * (1 - yf) + 110 * glow))

            idx = x * 4
            row[idx] = r
            row[idx + 1] = g
            row[idx + 2] = b
            row[idx + 3] = 255
        rows.append(bytes(row))
    write_rgba_png(path, width, height, rows)


def make_logo_svg(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="kgrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#6366f1"/>
    </linearGradient>
  </defs>
  <rect width="256" height="256" rx="56" fill="#0f172a"/>
  <circle cx="128" cy="128" r="82" fill="none" stroke="url(#kgrad)" stroke-width="20"/>
  <polygon points="128,74 182,128 128,182 74,128" fill="#f8fafc"/>
</svg>
"""
    path.write_text(svg, encoding="utf-8")


def main() -> int:
    make_logo_svg(ROOT / "branding" / "kanama-logo.svg")

    logo_targets = [
        ROOT / "branding" / "kanama-logo.png",
        ROOT / "config/includes.chroot/etc/calamares/branding/kanama/kanama-logo.png",
        ROOT / "config/includes.chroot/usr/share/plymouth/themes/kanama/kanama-logo.png",
    ]
    for target in logo_targets:
        make_logo_png(target, size=256)

    make_gradient_png(
        ROOT / "config/includes.chroot/etc/calamares/branding/kanama/kanama-welcome.png",
        width=520,
        height=320,
    )
    make_gradient_png(
        ROOT / "config/includes.chroot/usr/share/backgrounds/kanama/kanama-dark.png",
        width=1920,
        height=1080,
    )
    print("Generated Kanama OS SVG and PNG branding assets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
