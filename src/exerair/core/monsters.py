"""Pixel-art demons for the level track (48 x 64 px, palette PNGs stored as base64).

Three hand-made colours (purple, red, brown) are stored; the other kinds are the same drawing
with the body colours rotated to a new hue (eyes, horns, teeth and outlines stay as they are).
The white-ish hit-flash image is made from the same PNG by lightening its palette.
"""

import base64
import colorsys
import struct
import zlib

W, H = 48, 64

# kind -> (hue shift in degrees, brightness multiplier), applied to the red drawing
VARIANTS = {
    "green": (120, 1.0),
    "blue": (215, 1.05),
    "teal": (170, 1.0),
    "lime": (80, 1.1),
    "indigo": (250, 1.1),
    "magenta": (300, 1.2),
}
# ladder order: neighbours always differ (the 10th target reuses purple, far from the first)
KINDS = ("purple", "red", "brown", "green", "blue", "magenta", "teal", "lime", "indigo")

_ART = {
    "purple": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///f2cqMQWR+NFleIUJcIUFc"
        "IT9aIUFKGDYzECgcCBUQBg7+1SYAAAAVbq6jAAAAEHRSTlP///////////////////8A4CNdGQAAA65JREFUeNpd"
        "lE9oXFUYxX/ve/c1f1rq0KhY0XCdpkhME6cW7KJSr6PVhbQMLdKVpYikGxdjoQhu1I0ixRIrInUVCoKbypgWKlLD"
        "pVSkSPSZNI0xYfKaapZlqJIhee/d5+LNhEzv7nLu+c537z3f8TKgvrpNs7Fu9YoGLwP3PL3XwUVQ3NgJIOOsRri/"
        "vv5xoQ634SKgACg0ToyvjxWWw8IoJylAXgr3agPvkSORWZJ/v4XHJ8hLIZ9Dxv2H7J07f4J3njYAQOPeXnBhe5sD"
        "gwUwxRpQgZ2aDXHA+80VgO5OhoxxKD9yb5zzbGIo7827kwBvr3dvZpD2delCJtmo+/vDDoD0+96TT7lTW/o6NfCx"
        "W7cY1rdudN/SSFn9VE5k4+bGC6qDMQjT22ue2ESJ3sxA3PtVgG6z0inu/HZx3aEhY7an55Oedz/ubhQ7GYM1mjQz"
        "tk20GF7WQuZWu9aaPc3uhx8E3NLxnmZPs/c6DwDU18dhVPRmoE7nEp135U51rZU49NPLk8a+Athy21fvMSMjt/ao"
        "RPUvG+JAyq12Z8I0nkoMxvUD1Noas1XAf9bTEEnZpQEDGgG6fPzT/MGyXkLsRBC1bu7m01J6DnCyW0PFalsHL8O9"
        "BpSY24PBKpOgnCojMLfP3+/P8I5GWbBXFOIiFK4KO1Oa0/dIoL8YJzcMdS0A/mVK85MyAFnRBso4QFgMqA7jI+4J"
        "oGbsImInI0U8xGcwtS+UWgWvgHFYDiDumxkDMJ0dLLWe0BoT1IVf0y+gShzYCARLbOLWnw/7T36J/gfAUbaYABC6"
        "/PD3y64SHdb5SxiDJcJLr9rpYK00+/rE3oFFUBgArnvZbJU3Fpgd8hEHvBgAMCC528I4LOYW+xng2mT+UZem9kM9"
        "dihUDFwrC+KqlJCbiOdB0tCHqFEW6kLFD/nqgu9eAmFHtCCntWAQrg7jR5WSfw4O4vRuKot8F0XCWngsHYumpYKy"
        "UIeI5OiiFoRL8EusyQ7SQHChuoLC/+i5H44HH7inV/7jbnlF39f0bX8MvUuAxV3IGKEGFWEB25qPqRoQHo6kmGgM"
        "YABBzpAC3AVdIAGIrUURnA2GiCE8skKjoQCCAwHCGiPzmuDMSASQAEUCizB4IQU/PtuamNyfb2mBkzchbXkcpQF5"
        "dDUSgPN0wdGNTJZie5w1Dr8WAZAkeQa05jw+lg4DSKLa0YZcBFTKzAjAAADPIAJaQ8K+fNp1AiCyEWTRlKPADhXR"
        "GQAuAkTXAfKU+R/YY2R2CuZUCAAAAABJRU5ErkJggg=="
    ),
    "red": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///bpYzNTjukLCegJiWeJiee"
        "JiWgJSZzGRxgFBhQEBQcCAr+1ScAAAAJLh3mAAAAEHRSTlP///////////////////8A4CNdGQAAA5dJREFUeNpd"
        "lMFrXFUUxn9z7n0kDlN9ieBK29sxmxZDn23sphYebYqCVF4KtTvpTsRKg/oHdC+FqbrpLnQrlgERF03kWVoUYtJr"
        "UwxSmdykEVfqKEMx5L77XLyZdKZ3d+7Hd75zOOc7tRLoPG4Y9t6DuhiolRCOU78NwUFzLxJAFnjsCA+/vP6wA7/A"
        "DUD3+e8u7LaZbO+/wMXqo1YC4TiM70viIJ3oR6jfpkqFLMB/tYBg3qTKVAEA/D0JyJVBWAGHgfhRB8igbhgSJ2K6"
        "6zDjowxZIAldTNZloZIYaES1S03g5/jc+PgwAx8/c5m/knA+uCsjgNLX6hcn7Dv6+WJEg8K7fdEcu/tQK0Odw/rm"
        "VTlztr1RUxlTZggIb4iYA5vlQZXIKYb7SOynKUB9YVQDO8vo6wPSotHIf2rkSzRHGYcW6dEDdd+MVAW/Rr1Gr9Gr"
        "66eB4GYavUavsdWP9ROxu60m5/fmUyuBztMVmYoR3kOdzD9ZfbU9d2+mCJE92gfQ/mRu1raiubV/bGIfZXvlqhSd"
        "3coofUpxLCsGGuudFmM7curIxlbMo8wZpgwaiL4g2pHmBsm/qAwz6Dws+vTEbHAToOKi2F22dCrxP1Hf+2peXaVU"
        "lPQZ63l6x89yOQYoChwrqw4hzMMO/vS1GEBZ3lo6ltxEQ5r/YFyOdIEyYTk6AAnCwzuzOw6qOdQsr00fLAhO8H5R"
        "61lwMaF0fmVFBWVBhxztWcRsd5HNWCeAddwX2sprnfI7MbwdA0TJWRLBfIh/5Q4nAe5DKKxFTaP5o4WypN9pcIAw"
        "rWjTFN43uuBMDtAFiq8UhckQmZoq57nVn51DZbh7xfI5wS8etAkZ2MppCjOjIgRO/7ZtZTvFQGkhLyABCfmSfpFg"
        "cwPUYPfEKm2SjtD+2Lvr1+HZSuWbsQsmK0DQV19285lnsgIyEpdDLlxK3Zjp6vn8yV6lX5MKrbz4wH3rPzdsll0g"
        "WMgsIi24+RnzhXHNmTip9tAmTQGFQbfIn3M42/cXCBRHczzp6YnJpsHTBjwIOl3TIPlSiXFoMigeLKPxObOwf7us"
        "dTFQKFDTCoFT+q6JtkOtfyMsTVQb4dAFP8/u6+FIv4lpQD4yAhd3LLqrJoCQQBvkhcdOAM7h7Us5IJYiQ5oDfxhg"
        "O+1WGqqKB2ZMPfGIDzVyAyAf6394DRxGNH2j7EAMZWVKGbq7adhICZvV6IfulQPEdBhsN/8D5NFkgzgEn/YAAAAA"
        "SUVORK5CYII="
    ),
    "brown": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///YyquwckOZXzaGTiuETiqE"
        "TiiDTix6RydSLxwsGRAbCgn+1ScAAABanGASAAAAEHRSTlP///////////////////8A4CNdGQAAA7xJREFUeNpd"
        "lM9rVFcUxz/3vpsfjdPOk5SCxch1mBZSMvI0oS5q4qvaduNibKF0VUKhi/5AUvwH2mV3MQQLgUpq19qpFCxo9ZnG"
        "QqHGlxprURwvGigFCS9xag3z3r1dvJmp49md++X7Pefcw/kKB9QfFTSdWBmQGoQD+yoDC2ANlDqZBOQ8jwz21tzc"
        "XB3+gFPkAPi8X789D+J8vT6JD7kU9s2E/nEHoH6EF8+2GfI4PF7CAY9BzNCRAnhICETtNAeGfSjqs+BC2Ka7GMqZ"
        "Ioj+boaczltB+vPMPAEgxDQA7u3+/icZ4PfObBXS/9Caz7uB4LOBSefe7R3srgGwpWfSbW7pNKxazzea7x15XVxm"
        "dTtdwHATeXfdraZl/bLuYsCXIcDA/FM1DrY31fkTl8fKoTtDy3eGlm+fv5s/tBnD0KABzYUWVbgW8mdvo9AoNAbU"
        "04A1Y4VGoVG4190uSH75xqkPOgMLB9TpDqlzhv04o1o7dm33pYNLY21AAgyha97i+sr6wkZssETtAQcxVK8eWKva"
        "iUSnC4Qt4OZVFfRlu87YaEetiQqxJgc8KX7/qOZpDqwfeckS2ZaU/XqHtdO4APvwkrkXhTI82apxvwLekoEUkjA2"
        "hCDhdpwpcCIXDhhJatYgsZ+iH4SjtorAisJ5VKUan8y/pHxhNZ36mUFwY4BnRnqR3PS8S6TBLDwLokaTeLuyRoLI"
        "Mrie0liGok8PWxQ1pJ1KvYC94ywffg6VAJmA6kXFOz+MxPyK3htBCqSUAS05vXm1AqE547c2pIibEYpAU4NFbJJv"
        "UsKIChHZuWlPbUKgtmbruANOXA+ifUpKqRlPA49k59oeEPeVFxCuUpJ4RONx5pnTLAMJSzRjDRIJ/zBaQbAGJLZC"
        "T1CrIbK39izhSZv1TCSACiFdCZCSqsU7MVuRR9elRPqRLJUDLiCpxWFmqvREzu3HPpggNHF0CAksMp3wSewPfofY"
        "b6MkGglBMhbsh3Nc3O0qxaR4ZfW1eJ+CyPtiW3SNr5rf/vX3VjX6b8BOOegncFCCmQICIIHLG0CzdVHB7ChkCH+j"
        "tMslF5r00EyRkByO4TpH/UQv+JSvkMU3FIo+4w+B6zse+LjkeW3wAkCy6a08o7GVfBtrhJT4CSTDJ1KD5Lcnr/iN"
        "kpYwuQn2WMtrsIB84ZGRADP05a5UTHZIkKU2VbOJB7BbbOT5/86QZWj43vkdK0SeAvDUhOmlmDRTBbyCVDmRDIsP"
        "gTblXKdz10EkfLRaLNPlDNYAUtcBSgD8Bysefd/mgA8zAAAAAElFTkSuQmCC"
    ),
}

_prefix = None
_cache = {}


def _data_prefix() -> str:
    """Use the same src style as the existing sprites (with or without a data: prefix)."""
    global _prefix
    if _prefix is None:
        try:
            from exerair.core import sprites as sp

            _prefix = "data:image/png;base64," if sp.get("gun").b64.startswith("data:") else ""
        except Exception:
            _prefix = ""
    return _prefix


def _map_palette(data: bytes, fn) -> bytes:
    """Same PNG with fn(r, g, b) applied to every palette colour (PLTE chunk + fresh CRC)."""
    out, pos = [data[:8]], 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos:pos + 12 + length]
        if ctype == b"PLTE":
            body = data[pos + 8:pos + 8 + length]
            new = bytearray()
            for i in range(0, len(body), 3):
                new += bytes(fn(tuple(body[i:i + 3])))
            crc = zlib.crc32(ctype + bytes(new)) & 0xFFFFFFFF
            chunk = struct.pack(">I", length) + ctype + bytes(new) + struct.pack(">I", crc)
        out.append(chunk)
        pos += 12 + length
    return b"".join(out)


def _recolor(rgb, shift: float, vmul: float):
    """Rotate body colours only. Outlines (dark), teeth (grey/white), horns and eyes (yellow/beige) stay."""
    r, g, b = (c / 255 for c in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    hue = h * 360
    if v < 0.16 or s < 0.22 or 28 <= hue <= 75:
        return rgb
    r, g, b = colorsys.hsv_to_rgb(((hue + shift) % 360) / 360, s, min(1.0, v * vmul))
    return (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))


def _lighten(rgb, amount: float = 0.65):
    return tuple(int(c * (1 - amount) + 255 * amount) for c in rgb)


def png_bytes(kind: str, flash: bool = False) -> bytes:
    key = (kind, flash)
    if key not in _cache:
        if kind in _ART:
            data = base64.b64decode(_ART[kind])
        else:
            shift, vmul = VARIANTS[kind]
            data = _map_palette(base64.b64decode(_ART["red"]), lambda rgb: _recolor(rgb, shift, vmul))
        _cache[key] = _map_palette(data, _lighten) if flash else data
    return _cache[key]


def raw(kind: str, flash: bool = False) -> str:
    """Plain base64 (no prefix)."""
    return base64.b64encode(png_bytes(kind, flash)).decode()


def src(kind: str, flash: bool = False) -> str:
    """Value for ft.Image(src=...)."""
    return _data_prefix() + raw(kind, flash)
