import pytest

from exerair.core.game import (
    AMMO_SLOTS, ATTEMPT_SECONDS, KILL_BONUS, MONSTERS_PER_RUN, REPS_PER_MONSTER, TIERS, TRIES, Game,
)


def fail_fully(g):
    """miss, miss, relax, miss -> returns the event of the last (bonus) miss."""
    assert g.miss() == "retry"
    assert g.miss() == "need_relax"
    assert g.relax() == "bonus"
    return g.miss()


def test_manual_level_tiers():
    assert TIERS["T1"] == (5, 15, 35, 55, 75)
    assert TIERS["T2"] == (90, 120, 150, 175, 190)
    assert AMMO_SLOTS == TRIES + 1


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        Game("T9")


def test_targets_follow_the_tier_in_order():
    g = Game("T1")
    seen = []
    for _ in range(REPS_PER_MONSTER):
        seen.append(g.target)
        g.fire()
    assert tuple(seen) == TIERS["T1"]


def test_hit_rotates_right_to_the_next_level():
    g = Game()
    assert g.slots() == (None, 0, 1)
    assert g.fire() == "hit" and g.level == 1
    assert g.slots() == (0, 1, 2)


def test_track_edges_have_empty_slots():
    g = Game()
    for _ in range(g.total_levels - 1):
        g.fire()
    assert g.level == g.total_levels - 1
    assert g.slots() == (g.total_levels - 2, g.total_levels - 1, None)


def test_perfect_run_wins_with_expected_score():
    g = Game("T1")
    events = [g.fire() for _ in range(REPS_PER_MONSTER * MONSTERS_PER_RUN)]
    assert events[-1] == "win" and g.over and g.phase == "won"
    assert events.count("kill") == MONSTERS_PER_RUN - 1
    per_monster = sum(TIERS["T1"]) + REPS_PER_MONSTER * int(ATTEMPT_SECONDS) + KILL_BONUS
    assert g.score == per_monster * MONSTERS_PER_RUN
    assert g.hits == 15 and g.kills == 3 and g.best == 75
    assert g.summary()["won"] is True


def test_one_miss_then_hit_resets_the_tries():
    g = Game()
    assert g.miss() == "retry" and g.ammo == TRIES - 1
    assert g.fire() == "hit"
    assert g.ammo == TRIES and not g.bonus and g.level == 1


def test_two_misses_force_a_relax_then_bonus_try():
    g = Game()
    g.miss()
    assert g.miss() == "need_relax" and g.phase == "relax"
    assert g.fire() == "ignored" and g.miss() == "ignored"      # inputs blocked while relaxing
    assert g.relax() == "bonus" and g.ammo == 1 and g.bonus and g.phase == "aim"


def test_bonus_try_success_continues_forward():
    g = Game()
    g.fire()
    g.miss(); g.miss(); g.relax()
    assert g.fire() == "hit"
    assert g.level == 2 and g.ammo == TRIES and not g.bonus


def test_fail_on_level_one_is_eaten():
    g = Game()
    assert fail_fully(g) == "eaten"
    assert g.over and g.phase == "eaten" and g.health == 0
    assert g.fire() == "ignored"
    assert g.summary()["won"] is False


def test_fail_on_a_later_level_rotates_left_and_replays_the_previous_level():
    g = Game()
    g.fire(); g.fire()                       # now on level index 2
    assert fail_fully(g) == "back"
    assert g.level == 1 and g.steps_back == 1
    assert g.phase == "aim" and g.ammo == TRIES and not g.bonus
    assert g.target == TIERS["T1"][1]        # replaying the previous level's target
    assert g.health == 40                    # 100 -> 80 -> 60 -> 40


def test_stepping_back_across_a_monster_boundary():
    g = Game()
    for _ in range(REPS_PER_MONSTER):
        g.fire()
    assert g.level == REPS_PER_MONSTER and g.kills == 1 and g.monster_number == 2
    assert fail_fully(g) == "back"
    assert g.level == REPS_PER_MONSTER - 1 and g.monster_number == 1
    assert g.kills == 1                       # best progress is kept


def test_kill_bonus_is_paid_only_once():
    g = Game()
    for _ in range(REPS_PER_MONSTER):
        g.fire()
    before = g.score
    fail_fully(g)                             # back to the last level of monster 1
    assert g.fire() == "kill"                 # clearing it again
    assert g.score == before + TIERS["T1"][-1] + int(ATTEMPT_SECONDS)   # no second +50


def test_timeout_counts_as_a_miss():
    g = Game(attempt_seconds=2.0)
    assert g.tick(1.0) is None and g.time_left == pytest.approx(1.0)
    assert g.tick(1.5) == "retry"
    assert g.time_left == pytest.approx(2.0)          # fresh clock for the second try


def test_paused_clock_does_not_run_down_but_elapsed_counts():
    g = Game(attempt_seconds=5.0)
    assert g.tick(1.0, paused=True) is None
    assert g.time_left == 5.0 and g.elapsed == pytest.approx(1.0)


def test_relax_phase_has_no_timer():
    g = Game(attempt_seconds=2.0)
    g.miss(); g.miss()
    before = g.time_left
    assert g.tick(10.0) is None and g.time_left == before and g.phase == "relax"


def test_health_drops_on_misses_and_recovers_on_hits():
    g = Game()
    g.miss()
    assert g.health == 80
    g.fire()
    assert g.health == 90


def test_relax_without_need_is_ignored():
    assert Game().relax() == "ignored"
