import pytest

from exerair.services import auth


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("FLET_APP_STORAGE_DATA", str(tmp_path))


def test_signup_and_login():
    auth.create_user("A@x.com", "Ann", "password123", "patient", "adult")
    user = auth.authenticate("a@x.com", "password123")
    assert user.role == "patient"


def test_wrong_password_and_duplicate():
    auth.create_user("a@x.com", "Ann", "password123")
    with pytest.raises(auth.AuthError):
        auth.authenticate("a@x.com", "nope-nope")
    with pytest.raises(auth.AuthError):
        auth.create_user("a@x.com", "Ann2", "password123")


def test_password_is_hashed():
    assert "password123" not in auth.hash_password("password123")
