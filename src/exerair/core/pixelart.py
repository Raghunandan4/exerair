"""Tiny dependency-free pixel-art toolkit (standard library only).

Sprites are small palette-indexed bitmaps, the same shape of data an ESP32-S3
build can keep in flash, so the same art can later drive both targets.
"""
import base64
import struct
import zlib

Pixel = tuple  # (r, g, b, a)

PALETTE = {
    ".": (0, 0, 0, 0),
    "K": (26, 8, 8, 255), "R": (179, 38, 30, 255), "r": (126, 25, 18, 255), "L": (214, 72, 58, 255),
    "H": (233, 221, 191, 255), "h": (185, 167, 126, 255), "Y": (255, 216, 74, 255),
    "M": (59, 6, 6, 255), "W": (255, 255, 255, 255),
    "B": (138, 90, 43, 255), "b": (92, 58, 26, 255), "l": (185, 128, 63, 255),
    "G": (58, 58, 66, 255), "g": (85, 85, 95, 255), "S": (201, 138, 90, 255), "s": (156, 99, 57, 255),
    "O": (255, 138, 31, 255), "T": (255, 246, 200, 255), "D": (40, 24, 12, 255),
}


def mirror(half: list) -> list:
    """Author the left half of a symmetric sprite; get the full sprite."""
    return [row + row[::-1] for row in half]


def rows_to_pixels(rows: list, palette: dict = PALETTE) -> list:
    return [[palette[ch] for ch in row] for row in rows]


def scale_pixels(px: list, k: int) -> list:
    """Nearest-neighbour upscale so the pixels stay crisp."""
    out = []
    for row in px:
        wide = [p for p in row for _ in range(k)]
        out.extend([list(wide) for _ in range(k)])
    return out


def tint(px: list, color: tuple, amount: float) -> list:
    """Blend every visible pixel toward `color` (used for the white hit flash)."""
    out = []
    for row in px:
        new = []
        for r, g, b, a in row:
            if a == 0:
                new.append((r, g, b, a))
            else:
                new.append(
                    (
                        int(r + (color[0] - r) * amount),
                        int(g + (color[1] - g) * amount),
                        int(b + (color[2] - b) * amount),
                        a,
                    )
                )
        out.append(new)
    return out


def png_bytes(px: list) -> bytes:
    height, width = len(px), len(px[0])
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in px)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def to_base64(px: list) -> str:
    return base64.b64encode(png_bytes(px)).decode("ascii")
