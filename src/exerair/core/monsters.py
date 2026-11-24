"""Pixel-art demons for the level track (48 x 64 px, palette PNGs stored as base64).

purple = monsters 1, red = monster 2, brown = monster 3 on the level track.
The white-ish hit-flash image is made from the same PNG by lightening its palette.
"""

import base64
import struct
import zlib

W, H = 48, 64
KINDS = ("purple", "red", "brown")

_ART = {
    "purple": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///azrGNPmSMO2NeIUJcIUFc"
        "IT9aIUFZHz8zECgyECgSBg4QBg4AAABHR0cOAAAAEHRSTlP///////////////////8A4CNdGQAAA+lJREFUeNpd"
        "lF+IlFUYxn/n3W9UptE9K/1BcWfPDirSRVmEF2E7345uQYRO0YUEUYbYTRfiRdGdQhDd2CoFERGDIXSV458gMvVz"
        "S6ubZZe0ZP/Mnl1DKmw8brOCO7PndPE5224HDhzO8z7ned+X87wqAPWbOcPiupoVAyqA38YDl8BbKIDfRnYIBJAK"
        "c44w9um34zX4FY4DEQDa7apkB7Ud0ft5HQ3pU4QBh2zss+UR9c+XsP406VOoo+BxoWqn/wB1jDaABmquH3zSzi0F"
        "1mmITRUowzrDojigLBpYBWoJQwYZyABQr3CUJYxIXr1xAWBfdtVSDdYUVuU1wtv+6uAygPqJV6rGv7NzD3eWAbN6"
        "RFbE/Clpxf9peGZ3CqHy3g/NB+9nmQb4PXQ87hDPgCotZaDCuzFANv6xtEw8tA8U2zfpuvbxZPfoZPfo+Lnb6UU7"
        "cEtCgwa0zuhl4vDbykaukWtkI/M/IEw9lWvkGrkZltUBiisV2L+YgwrA7XRrB0oDd0zKCG+uvGfCwPkdF+JkJ4qk"
        "39yvw6yTqx3H1BCXCwlhPl4scMbWc7VcrMoLeYCTbY1rhwHpUQaslFrhIbfRIMAjEmQv08xsnaIjuZw5hQYBP+Z7"
        "/ec4/GzGBIpJ8dIwqIDfA/SomxsoU43Kt/TcQqYfgesF2Sw3eMsQVeHU2bkgC5aIcAjWj4W7pz23wO/Iqq+LumaE"
        "ADJE7181iSDsuHi3UfQOhImIA3kE8S8A1XIyoSS56ITmhp4jluFCXSqgOl38ZGeinkf8iZkY0LZz11aArjB7Ko4z"
        "w8KE/4JwgHqmakE4qZrFZki7m5fujzCN9H+VLhJncCKsEDt1xvfYbpM2NY5JlEUtfJNMZ+71/r79Uu+mcYjUbgfw"
        "vYixoa8XbC+TQOtpB6D2CoAX27KF1DmXAfXdeS0AF2qbHbV5T4aoqdHnSh1O/CEMakwrFDSdeZaqK3UwJcQywvuf"
        "SIhBWGvHZg8aCbuDcCWvxcZGKtCHN5t4cYKvRq0wbwt+0I6KIUqgpvWUbr00bgTFJPqn1Z2EPhzi6iOZsypC5EOe"
        "M8fkwGrU0MvaoJDOcogLgmNCnAwyY7iTsSSgE7QWYNgCI89YeaJpVFHhyjgnqIPaa+icBq1pKqCZJERkjkQbXAs1"
        "03cT5zKhC+a2Rwjz5K8bZF/eAjRxFIgShC0fLGjk78/uG2YaQN4wAq/9rPBd2NRhJmjk4btOAA6zEuLUlUE5KbT9"
        "YViNDKWUXBMMOAEU3Cr5bgBpzbVHG3IckBq/PAYQBQ08qpSAMbCGQjqF+nMOENUeMkJtDV2sjabc8pHhnUOLrjvV"
        "6VLuv5VUlpgOSX8UAAAAAElFTkSuQmCC"
    ),
    "red": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///m1LLNTjvLTjieJySgJiWe"
        "JieeJiVgFRlgFBhgExkcCAocBwoAAABPP57/AAAAEHRSTlP///////////////////8A4CNdGQAABCNJREFUeNpd"
        "lE9sFFUcxz/vzYwQ2u2+3VIS0oa+douJJOiwhSZe6BJIvRgZasGr8ahRMBo9yAFiQmLCAUyMidG4eqRgtkQOHqor"
        "JF6UdiokEvtv2tIgwXZf2ULA3Z3nYdu6dZJ3mHzf9/f9/n6/ma+wwMzjDsXGc3fbQw3CQtxH089gTYlusAfYdh0k"
        "IPM8MsSTw5fuz8IifEsdQClemZkqksx/MlsKUFAvRTxg2NqSU/G4cn+A9pF1hrwIT+I4lL1dL4L4BsDdMFNKJ8Ge"
        "WX+VAOxR0LowAc7rsFP9x7DgUMtOo++AaGDIC/TGGnO4bAtcpEFjh/joGvR+J99/spVG4IH6p//HlawdqEVnNgHb"
        "5WfFZ16Y/fA455xGV/wdh7hnnSo4V+rzFBaAO3PnnaGDo/NC5tjfYJdn33bsTG0BLZGqUUPkJs77AE1fi00aFI+w"
        "1mpyEyDyJBLhdCIcI72ZsXOYMmWQC5pGV/BnWzlRbl7dtvp/IF7JJMqJcvM8mzoHaX/Jd3NkvXSdUVo7oEwKWNF1"
        "hj2B22EGb/SH+0aHrHpYGNTrO+flKPeIG4dWMiMPw+johl0vCD19OfDt2F5aurvsusZfNy+w5anTOfhTOiLth4Hp"
        "0QgLU+9UWpdaO+WuzDSehuRKj0aC/aoaJAaXbqUcdTuqxNWpMLUMLtiO324vRvURGi9tXF2SIOFeIVioHOekAhhb"
        "JmJ4JkLY+CV0hM7e0NrP7/XibPV6lqufuhAU7vlhFDk5QGq+9JqNCnC5f+34cCgsWTCISA/FNYc4kiw3XfZkD9yM"
        "iO10bWYyLWSEcm1+xa3aSY59r7EtrY7GUFDhgogH3KpX2xU50tf+UqEvmRQQz3dL65+m6eAiAbAU+TTbuYh0i3DF"
        "H5FYLRJc8aCowz7XJCThXJe0b3a5VTIFgAw+lV9TKqZfSLl/1Z5hur5PB7ycKM6OTR2SPJg8ls/h1xEfPA5lsq6S"
        "iKHhA0WnLagZsCEUmqzqwoj4gwm3PcJr2q2hxjPtNtpdzCGlDT+uqC8uYVrqGte2vtaZqyAk3umh8GR/hbUv7ajV"
        "cyGMS94KClt8452aDjeyYN+i2CfiAXjv83Pvil49syJqfZ10jyXVREaKPIxe5GSLjnperQVA2hcTfpfEuGjkBVNI"
        "RqgCYBRdRkloPlxQMUF3Kp0p+1UiDFWMRKaKbai2kclxOpXjoBWVhcu4xKWaMo/al6QwQtecimeU166VhMPyrnbm"
        "RUt9XF6kWvGKRvLcifgUiYOJ7FoTuwzIN7SE4OkI0rgpINZQwKZ3PI4kwFmWix2jIcgCcaBkeiNegd9z9d9VSoNe"
        "AwQQxLdUfVGqftVFXgUobFnTTpjtsEcICUqB4ikoixwvo0CK9cgw6OdnfcbmfOZMYzLEESD1skmVVD1l/gUuZp95"
        "+cfi0wAAAABJRU5ErkJggg=="
    ),
    "brown": (
        "iVBORw0KGgoAAAANSUhEUgAAADAAAABABAMAAACuDul1AAAAMFBMVEX///////3+///RvZewckOETyqGTiuETiyE"
        "TiqETiiDTixdNR9SLhwZDgobCgkAAAAqZZQoAAAAEHRSTlP///////////////////8A4CNdGQAAA+pJREFUeNpd"
        "lE1sFVUUx3/3zkxfX2vppS0kGk0uBRdPhU6RyKbAYKqSgPJQoq4McWFiXLSYmGhiSIkhbjA8KokfC9PgQpP6UYWu"
        "ABmKYgy1DPAC8SN1DEtLuYW+0td5M+PivZY+zuqe+7v/e+7JPeeIFJice0CzZMUmqUGkkDxF0xgkIXQueRKQQ8yF"
        "JH8NDw9PwjU4DtgAKPPaUGUExDjsQ0H1KpJnDdnnWw0I6yt46EeqVyGPwt0zpgUqGRCDLAIAZoQL1tCiWwU5BW23"
        "jkGchwc1S8EBJ9UKbKteIQvVpyDUEIPLAEIcBSDdns0uV4CyPxIiVXtTU6huLMbw3jANu9t6X+Yz6hWAvWdqHvDr"
        "FRfE6i7sL9+Z/aajDuQWYIWfdvx7Z6/QdQr4PA+Qzd8XY6+qLfzFg2nVir3TW29Mb70xNf5PdWNRkYMSJVg4V/tk"
        "kdbIH6tLzaXmUvbO/SCZeaa51FxqGuM+wGT0Q2rvkXo5mKTelspnR4obHLyywX96YjOA2FhLsNW4gf3ruHM1M5FR"
        "OnIKx2sJdhPgnnn7VP+KPqPLv9Bfy/z6WcdrrGz9rruw4kiZjEcaVoEtk7F3A6Xpm9l/N6KQ+NVXJa/oyyms6vO9"
        "n8c3GeXB5deRgFvcBmIqhNhFe8EILkj42684IC0DicLlCR2kIZLkLdyL+Y7YNQIxk/0Ne70bHKjm8WgwGg0UTTuk"
        "mwErzHUjuW7b3xPlDxnRAmKEMsHDmTSUICoVOBn9fvUnaFVk+NOmgEz6I+Hx6i5m3+zENkC8EfonbLqv9/h8jd5x"
        "HipA2VoHaMml+dM9kA+/qJVDxiZY8LHxDD6MEpnqT0rINXhIvKDYCJHX29bik2yJ4oBPKiClYlfFcwim000gT2Qs"
        "l/6TtElsRnb5kW2CWxOA5iLlIA+SFC7Q24MIZgATdZFxh4YQ8XPbz+KIKG14wQC2B5Wii5C4l3COfbzNOnAuvaKk"
        "CsSaDpfTSAKTj0wep9Al+0xycwOuCQq9SGCUAcN7RrUfQfQkBVPI9YOIDzc7w9kPB1yn5cnx896sfqTjPxvOSbkz"
        "GGaQWf/07RObt7vT2pIdwIsSwgFAARoudwJRraO8Q6ugB7tFrFx/yxxewGEhRoJ5fApGeb891OcV6y4QB9csJI1B"
        "2ApJ4wdGkd5UebBcFyTzopTVxFsAsKbxWMMZkOQ+jQwWp5Z3ce9KLWFfGeKDAASKCBANc6ENMEjjfgC2mNsOyLbZ"
        "mlQzjwBwRWfVvzcZ0jQOoXhJLc0i5HEAkdk5AxVdji3gMaQErYG0LGKFtX5tCCDlvUH20re2oiVzbG39AEhCQOpJ"
        "gE4A/gftN4ZBti23RgAAAABJRU5ErkJggg=="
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


def png_bytes(kind: str, flash: bool = False) -> bytes:
    key = (kind, flash)
    if key not in _cache:
        data = base64.b64decode(_ART[kind])
        _cache[key] = _lighten_palette(data) if flash else data
    return _cache[key]


def _lighten_palette(data: bytes, amount: float = 0.65) -> bytes:
    """Same PNG with every palette colour blended toward white (PLTE chunk + fresh CRC)."""
    out, pos = [data[:8]], 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos:pos + 12 + length]
        if ctype == b"PLTE":
            body = bytes(int(c * (1 - amount) + 255 * amount) for c in data[pos + 8:pos + 8 + length])
            crc = zlib.crc32(ctype + body) & 0xFFFFFFFF
            chunk = struct.pack(">I", length) + ctype + body + struct.pack(">I", crc)
        out.append(chunk)
        pos += 12 + length
    return b"".join(out)


def raw(kind: str, flash: bool = False) -> str:
    """Plain base64 (no prefix)."""
    return base64.b64encode(png_bytes(kind, flash)).decode()


def src(kind: str, flash: bool = False) -> str:
    """Value for ft.Image(src=...)."""
    return _data_prefix() + raw(kind, flash)
