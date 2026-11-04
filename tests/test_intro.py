import pytest

from exerair.services import auth
from exerair.services import history as svc


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user():
    return auth.create_user("g@x.com", "Gia Test", "password123")


def test_highlights_without_history():
    u = _user()
    items = svc.intro_highlights(u, "mip")
    assert [h.kind for h in items] == ["last", "best", "today", "streak"]
    assert svc.target_cmh2o(u, "mip") is None


def test_highlights_with_history():
    u = _user()
    svc.seed_demo_history(u.id, days=120)
    for mode in ("mip", "mep"):
        items = svc.intro_highlights(u, mode)
        assert len(items) == 4
        assert items[0].kind == "last" and "reps" in items[0].value
        assert svc.target_cmh2o(u, mode) > 0
