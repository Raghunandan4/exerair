import pytest

from exerair.services import auth, profile


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def test_member_since_is_a_date():
    u = auth.create_user("m@x.com", "Mia Test", "password123")
    since = profile.member_since(u.id)
    assert since is not None and len(since) == 10 and since[4] == "-"
    assert profile.member_since(9999) is None
