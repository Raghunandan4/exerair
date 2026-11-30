import pytest

from exerair.core.game import Game
from exerair.core.start import start_for


def test_start_for_steps_one_below_the_reachable_target():
    assert start_for(82) == ("T1", 55)
    assert start_for(100) == ("T1", 75)
    assert start_for(130) == ("T2", 90)
    assert start_for(300) == ("T2", 175)
    assert start_for(5) == ("T1", 5)
    assert start_for(0) == ("T1", 5)


def test_game_can_start_part_way_up_the_ladder():
    assert Game("T1").idx == 0
    g = Game("T1", start_target=55)
    assert g.target == 55 and g.idx == 3
    g = Game("T2", start_target=120)
    assert g.target == 120 and g.idx == 1
    assert Game("T2", start_target=55).idx == 0        # not on this tier's ladder: start at the beginning
    assert Game("T1", start_target=None).target == 5


@pytest.fixture
def user(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))
    from exerair.core.storage import db, init_db
    init_db()
    with db() as conn:
        conn.execute("INSERT INTO users (email, name, role, age_band, password_hash) VALUES ('a@b.c','A','patient','adult','x')")
        return conn.execute("SELECT id FROM users").fetchone()[0]


def test_previous_max_picks_the_newest_of_calibration_and_game(user):
    from exerair.core.storage import db
    from exerair.services.calibration import latest_calibration, previous_max, save_calibration
    assert previous_max(user, "mip") is None
    save_calibration(user, "mip", 82.5, 90)
    got = previous_max(user, "mip")
    assert got["value"] == 82.5 and got["source"] == "calibration"
    assert previous_max(user, "mep") is None                  # modes are separate
    with db() as conn:                                          # a later game with a better hit
        conn.execute("INSERT INTO game_scores (user_id, mode, tier, score, hits, kills, best_cmh2o, played_at) "
                     "VALUES (?, 'mip', 'T1', 100, 3, 3, 75, '2999-01-01 00:00:00')", (user,))
    got = previous_max(user, "mip")
    assert got["value"] == 75 and got["source"] == "game"
    save_calibration(user, "mip", 60, 75)                      # calibrations are timestamped too
    assert latest_calibration(user, "mip")["value"] == 60
