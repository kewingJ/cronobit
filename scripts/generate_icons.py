#!/usr/bin/env python3
"""Generates the Cronobit icons (PNG) with the standard library only.

    python3 scripts/generate_icons.py

Icon: indigo clock face with two white hands. The "active" variant adds an amber dot,
shown while a timer is running (same meaning as in the UI).
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = (0x3A, 0x3D, 0xAF)
PROGRESS = (0xE3, 0x9A, 0x1E)
WHITE = (0xFF, 0xFF, 0xFF)
SUPERSAMPLE = 4


def segment_distance(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def shade(x: float, y: float, active: bool) -> tuple[tuple[int, int, int], float] | None:
    """Color of the topmost shape at normalized point (x, y), or None if transparent."""
    if active and math.hypot(x - 0.80, y - 0.80) <= 0.18:
        inner = math.hypot(x - 0.80, y - 0.80) <= 0.125
        return (PROGRESS if inner else WHITE), 1.0
    if math.hypot(x - 0.5, y - 0.5) > 0.47:
        return None
    # Hands at 12 and roughly 4 o'clock, meeting at the center.
    hands = [((0.5, 0.5), (0.5, 0.22)), ((0.5, 0.5), (0.69, 0.62))]
    if min(segment_distance(x, y, a, b) for a, b in hands) <= 0.055:
        return WHITE, 1.0
    return BRAND, 1.0


def render(size: int, active: bool) -> bytes:
    rows = []
    n = size * SUPERSAMPLE
    for py in range(size):
        row = bytearray([0])  # PNG filter type: none
        for px in range(size):
            r = g = b = a = 0.0
            for sy in range(SUPERSAMPLE):
                for sx in range(SUPERSAMPLE):
                    x = (px * SUPERSAMPLE + sx + 0.5) / n
                    y = (py * SUPERSAMPLE + sy + 0.5) / n
                    hit = shade(x, y, active)
                    if hit:
                        (cr, cg, cb), alpha = hit
                        r, g, b, a = r + cr * alpha, g + cg * alpha, b + cb * alpha, a + alpha
            samples = SUPERSAMPLE * SUPERSAMPLE
            if a:
                row += bytes((round(r / a), round(g / a), round(b / a), round(255 * a / samples)))
            else:
                row += bytes(4)
        rows.append(bytes(row))
    return png(size, b"".join(rows))


def png(size: int, raw: bytes) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)  # 8-bit RGBA
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def main() -> None:
    extension_icons = ROOT / "extension" / "public" / "icons"
    web_public = ROOT / "web" / "public"
    extension_icons.mkdir(parents=True, exist_ok=True)
    web_public.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 48, 128):
        (extension_icons / f"icon-{size}.png").write_bytes(render(size, active=False))
        (extension_icons / f"icon-active-{size}.png").write_bytes(render(size, active=True))
    for size in (32, 128):
        (web_public / f"icon-{size}.png").write_bytes(render(size, active=False))
    print("Icons written to extension/public/icons and web/public")


if __name__ == "__main__":
    main()
