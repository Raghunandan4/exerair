from datetime import date

import pytest

from exerair.services import auth
from exerair.services import game as gsvc
from exerair.services import history


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user():
    return auth.create_user("g@x.com", "Gus Test", "password123")


def run(score, **kw):
    base = {"tier": "T1", "score": score, "hits": 5, "kills": 1, "best": 75, "won": False, "seconds": 60}
    base.update(kw)
    return base


def test_ranks_and_top_list():
    u = _user()
    assert gsvc.save_run(u.id, "mip", run(100))["rank"] == 1
    assert gsvc.save_run(u.id, "mip", run(300))["rank"] == 1
    assert gsvc.save_run(u.id, "mip", run(200))["rank"] == 2
    assert [t["score"] for t in gsvc.top_scores(u.id, "mip", "T1", 3)] == [300, 200, 100]
    assert gsvc.best_score(u.id, "mip", "T1") == 300


def test_ties_keep_the_earlier_run_ahead():
    u = _user()
    gsvc.save_run(u.id, "mip", run(100))
    assert gsvc.save_run(u.id, "mip", run(100))["rank"] == 2


def test_ranking_is_separate_per_mode_and_tier():
    u = _user()
    gsvc.save_run(u.id, "mip", run(500))
    assert gsvc.save_run(u.id, "mep", run(10))["rank"] == 1
    assert gsvc.save_run(u.id, "mip", run(10, tier="T2"))["rank"] == 1
    assert gsvc.best_score(u.id, "mep", "T2") is None


def test_a_run_is_also_logged_as_a_training_session():
    u = _user()
    gsvc.save_run(u.id, "mip", run(200, hits=5, best=75, seconds=40))
    day = history.load_days(u.id)[date.today()]
    assert day.mip_reps == 5 and day.mip_peak == 75


def test_zero_hit_run_is_scored_but_not_logged():
    u = _user()
    gsvc.save_run(u.id, "mip", run(0, hits=0, best=0))
    assert history.load_days(u.id) == {}
    assert gsvc.best_score(u.id, "mip", "T1") == 0
