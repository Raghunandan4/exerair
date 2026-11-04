import base64
import struct
import zlib

from exerair.core import pixelart as pa
from exerair.core import sprites as sp


def parse_png(b64):
    data = base64.b64decode(b64)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, chunks = 8, {}
    while pos < len(data):
        n = struct.unpack(">I", data[pos : pos + 4])[0]
        kind = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + n]
        crc = struct.unpack(">I", data[pos + 8 + n : pos + 12 + n])[0]
        assert crc == zlib.crc32(kind + body) & 0xFFFFFFFF
        chunks[kind] = body
        pos += 12 + n
    w, h = struct.unpack(">II", chunks[b"IHDR"][:8])
    assert len(zlib.decompress(chunks[b"IDAT"])) == h * (1 + 4 * w)
    return w, h


def test_all_sprites_are_valid_pngs_with_expected_sizes():
    for name in ("demon", "imp", "gun", "flame_a", "flame_b", "muzzle", "scene"):
        for variant in ("normal", "flash"):
            s = sp.get(name, variant)
            assert parse_png(s.b64) == (s.width, s.height)
    assert (sp.get("demon").width, sp.get("demon").height) == (136, 156)
    assert (sp.get("imp").width, sp.get("imp").height) == (120, 125)
    assert (sp.get("scene").width, sp.get("scene").height) == (220, 100)


def test_sprite_rows_are_rectangular_and_use_known_palette():
    for rows in (sp.DEMON_HALF, sp.IMP_HALF, sp.GUN_HALF, sp.FLAME_A, sp.FLAME_B):
        assert len({len(r) for r in rows}) == 1
        assert set("".join(rows)) <= set(sp.PAL)


def test_mirror_is_symmetric():
    assert all(r == r[::-1] for r in pa.mirror(sp.DEMON_HALF))


def test_flash_variant_is_brighter_but_keeps_shape():
    n = pa.rows_to_pixels(pa.mirror(sp.IMP_HALF), sp.PAL)
    f = pa.tint(n, (255, 255, 255), 0.82)
    assert [[p[3] for p in r] for r in n] == [[p[3] for p in r] for r in f]
    assert sum(p[0] + p[1] + p[2] for r in f for p in r) > sum(p[0] + p[1] + p[2] for r in n for p in r)
