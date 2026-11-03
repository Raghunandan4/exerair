from exerair.ui.theme.profiles import profile_for


def test_each_band_has_profile():
    assert profile_for("child").key == "child"
    assert profile_for("senior").text_scale > profile_for("adult").text_scale


def test_progress_style_per_band():
    assert profile_for("senior").progress == "bars"
    assert profile_for("child").progress == "rings"
    assert profile_for("adult").progress == "rings"


def test_unknown_band_falls_back_to_adult():
    assert profile_for("???").key == "adult"
