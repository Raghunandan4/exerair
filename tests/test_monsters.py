import struct
import zlib

import pytest

from exerair.core import monsters as m


def chunks(data):
    pos = 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
        yield ctype, body, crc
        pos += 12 + length


@pytest.mark.parametrize("kind", m.KINDS)
@pytest.mark.parametrize("flash", [False, True])
def test_monster_png_is_valid_48x64(kind, flash):
    data = m.png_bytes(kind, flash)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (m.W, m.H)
    for ctype, body, crc in chunks(data):
        assert zlib.crc32(ctype + body) & 0xFFFFFFFF == crc, ctype


def test_three_distinct_monsters_and_a_lighter_flash_image():
    assert len({m.raw(k) for k in m.KINDS}) == 3
    for k in m.KINDS:
        normal = dict((c, b) for c, b, _ in chunks(m.png_bytes(k)))
        flash = dict((c, b) for c, b, _ in chunks(m.png_bytes(k, True)))
        assert normal[b"IDAT"] == flash[b"IDAT"]                  # same shape
        assert sum(flash[b"PLTE"]) > sum(normal[b"PLTE"])         # lighter colours
