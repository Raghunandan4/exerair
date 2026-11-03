import pytest

from exerair.services import auth
from exerair.services import history as svc


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user():
    return auth.create_user("h@x.com", "Hal Test", "password123")


def test_seed_and_today_progress():
    u = _user()
    assert svc.seed_demo_history(u.id, days=120) > 0
    prog = svc.today_progress(u)
    assert prog.mip_pct > 0 and prog.best_mip > 0


def test_trophy_sync_is_idempotent():
    u = _user()
    svc.seed_demo_history(u.id, days=120)
    assert svc.sync_trophies(u.id)
    assert svc.sync_trophies(u.id) == []


def test_history_periods():
    u = _user()
    svc.seed_demo_history(u.id, days=120)
    for period, n in (("week", 7), ("month", 30), ("year", 12)):
        assert len(svc.get_history(u.id, period).buckets) == n
    assert svc.get_history(u.id, "all").buckets
