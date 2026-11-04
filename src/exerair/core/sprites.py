"""Game art for Breath Blaster: monsters, gun, torch, muzzle flash, corridor.

Everything is generated from small ASCII bitmaps so there are no image files to
manage, and the same bitmaps can be reused by the ESP32-S3 build later.
"""
import math
from dataclasses import dataclass
from functools import lru_cache

from exerair.core.pixelart import PALETTE, mirror, rows_to_pixels, scale_pixels, tint, to_base64

PAL = {
    **PALETTE,
    "A": (86, 16, 16, 255), "c": (120, 26, 24, 255), "C": (160, 36, 30, 255),
    "E": (205, 64, 50, 255), "F": (235, 110, 85, 255), "y": (230, 150, 30, 255),
}

DEMON_HALF = [
    "....HH...........",
    "....HHh..........",
    ".....HHh.........",
    ".....hHHh........",
    "......hHHKKKKKKKK",
    "......hHKAACCCCCC",
    ".......KAACCCCEEC",
    ".......KACCCCCEFC",
    ".......KAAKKKKKKK",
    ".......KAKYYYyKKA",
    ".......KAKKYYKACC",
    ".......KACCKKCCCC",
    "........KCCCCCCCc",
    "........KMMMMMMMM",
    "........KMWMWMWMW",
    "........KCMMMMMMM",
    "........KCMWMMMWM",
    ".........KCCCCCCC",
    ".....KKKKKACCCCCC",
    "..KKKAACCCCCCCCCC",
    ".KAACCCCEECCCCCCC",
    "KAACCCCCEFECCCCCC",
    "KACCCCCCEEECCCCCC",
    "KACCCcCCCEEECCCEE",
    "KACCCcAKCCCccccCC",
    "KACCCcA.KCCcccccc",
    "KACCCcA.KCccccccc",
    "KAACCcA.KCccccccA",
    ".KACCcA.KCccccccA",
    ".KACCcA.KCCcccccA",
    ".KACCcA..KCcccccA",
    ".KAACcA..KCCccccA",
    "..KACcA..KCCccccA",
    "..KAHcA..KKCCcccA",
    "..KHhHK...KCCcccA",
    "..KHhHK...KCCCccA",
    "...KKK....KCCCCcA",
    ".........KKCCCCCc",
    ".........KKKKKKKK",
]
IMP_HALF = [
    "H...........",
    "HH..........",
    ".HhKKKKKKKKK",
    "..KBBBBBBBBB",
    ".KBBlBBBBBBB",
    ".KBKKKKKKKKK",
    ".KBKYYyKBBBB",
    ".KBBKYYKBBBB",
    ".KBBBKKBBBBb",
    "..KMMMMMMMMM",
    "..KMWMWMWMWM",
    "..KBMMMMMMMM",
    "...KBBBBBBBB",
    ".KKKKBBBBBBb",
    "KBBBBBlBBBBb",
    "KBBBBBllBBbb",
    "KBBlBBBBBbbb",
    "KBBBBKBBBbbb",
    ".KBBBKBBbbbb",
    ".KBBlKBBbbbb",
    "..KBBKBBBbbb",
    "..KlBKKBBBbb",
    "..KllK.KBBBb",
    "...KK...KBBb",
    "........KKKK",
]
GUN_HALF = [
    "........KK", "........KG", "........KG", "........KG", "........KG", ".......KGG",
    "......KGGg", ".....KGGgg", "....KGGGgg", "...KGGGGgg", "..KGGGGGgg", ".KGGGGGGGg",
    ".KGGGGGGGG", "KsSSSSSSSS", "KsSSSSSsss", "KsSSSSSSss", ".KsSSSSSSS", "..KKKKKKKK",
]
FLAME_A = [
    "...Y....", "..YOY...", "..YOOY..", ".YOOOOY.", ".YOTTOY.", ".YOTTOY.", "..YOOY..", "...OO...",
    "..DDDD..", "...DD...", "...DD...", "...DD...",
]
FLAME_B = [
    "....Y...", "...YOY..", "..YOOY..", ".YOOOOY.", ".YOTTOY.", "..YTTO..", "..YOOY..", "...OO...",
    "..DDDD..", "...DD...", "...DD...", "...DD...",
]


@dataclass(frozen=True)
class Sprite:
    b64: str
    width: int
    height: int


def _muzzle_pixels(n: int = 24) -> list:
    c = (n - 1) / 2
    px = []
    for y in range(n):
        row = []
        for x in range(n):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy) / c
            ang = math.atan2(dy, dx)
            spike = 0.38 + 0.62 * abs(math.cos(2 * ang)) ** 3
            if r > spike:
                row.append((0, 0, 0, 0))
            elif r < 0.30:
                row.append((255, 250, 220, 255))
            elif r < 0.58:
                row.append((255, 216, 74, 255))
            else:
                row.append((255, 138, 31, 255))
        px.append(row)
    return px


def _corridor_pixels(w: int = 220, h: int = 100) -> list:
    cx, cy = w / 2, h * 0.46
    bw, bh = 0.16, 0.30
    out = []
    for y in range(h):
        row = []
        for x in range(w):
            u, v = (x - cx) / (w / 2), (y - cy) / (h / 2)
            au, av = abs(u), abs(v)
            if au < bw and av < bh:
                shade = 0.55 + 0.25 * (1 - av / bh)
                base = (70, 20, 20) if (x // 3) % 4 == 0 else (38, 12, 12)
                row.append((int(base[0] * shade), int(base[1] * shade), int(base[2] * shade), 255))
                continue
            if au * bh >= av * bw:                      # side walls
                d = 1.0 / max(au, 1e-3)
                wv = v / max(au, 1e-3)
                brow = int((wv + 3) * 2.2)
                fy = ((wv + 3) * 2.2) % 1
                fx = (d * 2.2 + (brow % 2) * 0.5) % 1
                mortar = fy < 0.12 or fx < 0.08
                base = (22, 26, 20) if mortar else (46, 52, 40)
                if not mortar and (brow * 7 + int(d * 2.2) * 13) % 5 == 0:
                    base = (54, 60, 46)
                bright = max(0.25, min(1.0, 1.15 - 0.09 * d))
            else:                                       # floor / ceiling
                d = 1.0 / max(av, 1e-3)
                wu = u / max(av, 1e-3)
                brow = int(d * 2.0)
                fy = (d * 2.0) % 1
                fx = ((wu + 3) * 2.2 + (brow % 2) * 0.5) % 1
                mortar = fy < 0.10 or fx < 0.08
                if v > 0:
                    base = (34, 22, 14) if mortar else (74, 52, 34)
                else:
                    base = (20, 20, 18) if mortar else (40, 42, 36)
                bright = max(0.22, min(1.0, 1.1 - 0.10 * d))
            row.append((int(base[0] * bright), int(base[1] * bright), int(base[2] * bright), 255))
        out.append(row)
    return out


def _build(name: str) -> tuple:
    """Returns (pixels, upscale factor)."""
    if name == "demon":
        return rows_to_pixels(mirror(DEMON_HALF), PAL), 4
    if name == "imp":
        return rows_to_pixels(mirror(IMP_HALF), PAL), 5
    if name == "gun":
        return rows_to_pixels(mirror(GUN_HALF), PAL), 5
    if name == "flame_a":
        return rows_to_pixels(FLAME_A, PAL), 4
    if name == "flame_b":
        return rows_to_pixels(FLAME_B, PAL), 4
    if name == "muzzle":
        return _muzzle_pixels(), 4
    if name == "scene":
        return _corridor_pixels(), 1
    raise KeyError(name)


@lru_cache(maxsize=None)
def get(name: str, variant: str = "normal") -> Sprite:
    """variant: "normal" or "flash" (white hit flash)."""
    px, k = _build(name)
    if variant == "flash":
        px = tint(px, (255, 255, 255), 0.82)
    px = scale_pixels(px, k) if k > 1 else px
    return Sprite(to_base64(px), len(px[0]), len(px))
