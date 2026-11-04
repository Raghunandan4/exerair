import pytest

from exerair.services import auth, profile


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def test_theme_mode_roundtrip_and_survives_profile_edit():
    u = auth.create_user("t@x.com", "Tia Test", "password123")
    assert profile.get_profile(u.id).theme_mode == "system"
    profile.set_theme_mode(u.id, "dark")
    assert profile.get_profile(u.id).theme_mode == "dark"
    profile.update_profile(u.id, name="Tia T", age_band="adult")
    assert profile.get_profile(u.id).theme_mode == "dark"


def test_invalid_theme_rejected():
    u = auth.create_user("t@x.com", "Tia Test", "password123")
    with pytest.raises(auth.AuthError):
        profile.set_theme_mode(u.id, "neon")
