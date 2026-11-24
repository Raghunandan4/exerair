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


def test_every_kind_has_its_own_colours():
    assert len(m.KINDS) == 9
    assert len({m.raw(k) for k in m.KINDS}) == len(m.KINDS)


def test_neighbouring_targets_never_share_a_colour():
    for i in range(10):
        assert m.KINDS[i % len(m.KINDS)] != m.KINDS[(i + 1) % len(m.KINDS)]


def test_flash_is_lighter_but_the_same_shape():
    for k in m.KINDS:
        normal = {c: b for c, b, _ in chunks(m.png_bytes(k))}
        flash = {c: b for c, b, _ in chunks(m.png_bytes(k, True))}
        assert normal[b"IDAT"] == flash[b"IDAT"]
        assert sum(flash[b"PLTE"]) > sum(normal[b"PLTE"])
