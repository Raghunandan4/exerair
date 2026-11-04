import itertools

import pytest

from exerair.ui.theme.profiles import profile_for


def _lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    chans = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = map(f, chans)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_each_band_has_profile():
    assert profile_for("child").key == "child"
    assert profile_for("senior").text_scale > profile_for("adult").text_scale


def test_progress_style_per_band():
    assert profile_for("senior").progress == "bars"
    assert profile_for("child").progress == "rings"
    assert profile_for("adult").progress == "rings"


def test_unknown_band_falls_back_to_adult():
    assert profile_for("???").key == "adult"


def test_dark_flag_changes_palette():
    assert profile_for("adult").card_bg != profile_for("adult", dark=True).card_bg
    assert profile_for("senior").bg_colors != profile_for("senior", dark=True).bg_colors


@pytest.mark.parametrize("band,dark", list(itertools.product(("child", "adult", "senior"), (False, True))))
def test_palettes_are_readable(band, dark):
    p = profile_for(band, dark)
    assert contrast(p.text, p.card_bg) >= 4.5
    assert contrast(p.muted, p.card_bg) >= 4.5
    for bg in p.bg_colors:
        assert contrast(p.header_text, bg) >= 4.5
    assert contrast(p.mip_color, p.card_bg) >= 3.0
    assert contrast(p.mep_color, p.card_bg) >= 3.0
