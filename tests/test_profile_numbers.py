import pytest

from exerair.services import auth, profile


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user():
    return auth.create_user("n@x.com", "Nia Test", "password123")


def test_numbers_and_text_are_both_accepted():
    u = _user()
    profile.update_profile(u.id, name="Nia", age_band="adult", height_cm=165, weight_kg=60.5)
    data = profile.get_profile(u.id)
    assert data.height_cm == 165 and data.weight_kg == 60.5
    profile.update_profile(u.id, name="Nia", age_band="adult", height_cm="170", weight_kg="62.5")
    data = profile.get_profile(u.id)
    assert data.height_cm == 170 and data.weight_kg == 62.5


def test_saving_the_prefilled_values_again_does_not_crash():
    """Settings pre-fills the fields from the saved profile and sends them back on Save."""
    u = _user()
    profile.update_profile(u.id, name="Nia", age_band="adult", height_cm="165", weight_kg="60.5")
    data = profile.get_profile(u.id)
    profile.update_profile(
        u.id, name="Nia", age_band="adult",
        phone=data.phone, height_cm=data.height_cm, weight_kg=data.weight_kg,
    )
    assert profile.get_profile(u.id).weight_kg == 60.5


def test_blank_numbers_clear_the_fields():
    u = _user()
    profile.update_profile(u.id, name="Nia", age_band="adult", height_cm="165", weight_kg="60")
    profile.update_profile(u.id, name="Nia", age_band="adult", height_cm="", weight_kg=None)
    data = profile.get_profile(u.id)
    assert data.height_cm is None and data.weight_kg is None
