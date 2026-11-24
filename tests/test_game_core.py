import pytest

from exerair.core.game import AMMO_SLOTS, ATTEMPT_SECONDS, FINAL_TRIES, TIERS, TRIES, Game


def fail_fully(g):
    """miss, miss, relax, miss -> returns the event of the last (bonus) miss."""
    assert g.miss() == "retry"
    assert g.miss() == "need_relax"
    assert g.relax() == "bonus"
    return g.miss()


def hit_level_one(g):
    """Hit all five T1 targets; the last hit raises the level prompt."""
    events = [g.fire() for _ in range(5)]
    assert events[:4] == ["hit"] * 4 and events[4] == "prompt"


def at_ninety(g):
    hit_level_one(g)
    assert g.shift() == "shifted"
    assert g.target == 90 and g.tier_name == "T2" and g.level_no == 2


def test_manual_level_tiers_and_ladders():
    assert TIERS["T1"] == (5, 15, 35, 55, 75)
    assert TIERS["T2"] == (90, 120, 150, 175, 190)
    assert AMMO_SLOTS == TRIES + 1
    assert Game("T1").ladder == list(TIERS["T1"] + TIERS["T2"])
    assert Game("T2").ladder == list(TIERS["T2"])


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        Game("T9")


def test_hit_rotates_right_and_slots_follow():
    g = Game()
    assert g.slots() == (None, 0, 1)
    assert g.fire() == "hit" and g.idx == 1
    assert g.slots() == (0, 1, 2)


def test_prompt_between_level_1_and_level_2():
    g = Game()
    hit_level_one(g)
    assert g.phase == "prompt" and g.target == 90
    assert g.fire() == "ignored" and g.miss() == "ignored" and g.relax() == "ignored"
    before = g.time_left
    assert g.tick(5.0) is None and g.time_left == before          # no clock at the prompt
    assert g.shift() == "shifted" and g.phase == "aim"


def test_finish_at_the_prompt_ends_the_session_without_failure():
    g = Game()
    hit_level_one(g)
    assert g.stop_here() == "finish" and g.over
    s = g.summary()
    assert s["won"] is True and s["failed_at"] is None and s["estimate"] is None
    assert s["best"] == 75 and s["cleared_all"] is False


def test_clearing_both_levels_wins():
    g = Game()
    hit_level_one(g)
    g.shift()
    events = [g.fire() for _ in range(5)]
    assert events[-1] == "win" and g.phase == "won"
    s = g.summary()
    assert s["cleared_all"] is True and s["kills"] == 10 and s["best"] == 190
    assert s["score"] == sum(g.ladder) + 10 * int(ATTEMPT_SECONDS)


def test_starting_on_level_2_has_no_prompt():
    g = Game("T2")
    events = [g.fire() for _ in range(5)]
    assert events == ["hit"] * 4 + ["win"]


def test_failing_the_very_first_target_is_eaten():
    g = Game()
    assert fail_fully(g) == "eaten"
    assert g.failed_at == 5 and g.estimate == 2.5 and g.health == 0
    assert g.fire() == "ignored"


def test_miss_at_90_steps_back_to_75_then_one_last_try_at_90_then_eaten():
    g = Game()
    at_ninety(g)
    assert fail_fully(g) == "back"                    # tries, relax and bonus all failed
    assert g.mode == "check" and g.target == 75 and g.idx == 4 and g.steps_back == 1
    assert g.ammo == TRIES and not g.bonus
    assert g.fire() == "recheck"                      # 75 hit again: consistent
    assert g.mode == "final" and g.target == 90 and g.ammo == FINAL_TRIES
    assert g.miss() == "eaten"                        # one try only, no relax
    assert g.failed_at == 90 and g.estimate == pytest.approx(82.5)
    s = g.summary()
    assert s["estimate"] == pytest.approx(82.5) and s["best"] == 75 and s["won"] is False


def test_last_try_success_continues_with_normal_rules():
    g = Game()
    at_ninety(g)
    fail_fully(g)
    assert g.fire() == "recheck"
    assert g.fire() == "hit"                          # the single try at 90 works
    assert g.target == 120 and g.mode == "normal" and g.ammo == TRIES and g.idx == 6


def test_failing_the_consistency_check_ends_the_run_with_a_lower_estimate():
    g = Game()
    at_ninety(g)
    fail_fully(g)                                     # now replaying 75
    assert fail_fully(g) == "eaten"
    assert g.failed_at == 75
    assert g.estimate == pytest.approx((55 + 75) / 2)


def test_check_can_use_relax_and_bonus_like_any_target():
    g = Game()
    at_ninety(g)
    fail_fully(g)
    assert g.miss() == "retry" and g.miss() == "need_relax"
    assert g.relax() == "bonus" and g.fire() == "recheck"


def test_final_try_has_no_relax_and_a_timeout_counts_as_a_miss():
    g = Game(attempt_seconds=2.0)
    at_ninety(g)
    fail_fully(g)
    g.fire()
    assert g.tick(5.0) == "eaten"


def test_one_miss_then_hit_resets_the_tries():
    g = Game()
    assert g.miss() == "retry" and g.ammo == TRIES - 1
    assert g.fire() == "hit"
    assert g.ammo == TRIES and not g.bonus and g.idx == 1


def test_two_misses_force_a_relax_then_bonus_try():
    g = Game()
    g.miss()
    assert g.miss() == "need_relax" and g.phase == "relax"
    assert g.fire() == "ignored" and g.miss() == "ignored"
    assert g.relax() == "bonus" and g.ammo == 1 and g.bonus and g.phase == "aim"


def test_timeout_counts_as_a_miss_and_the_clock_resets():
    g = Game(attempt_seconds=2.0)
    assert g.tick(1.0) is None and g.time_left == pytest.approx(1.0)
    assert g.tick(1.5) == "retry"
    assert g.time_left == pytest.approx(2.0)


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


def test_level_position_helpers():
    g = Game()
    assert (g.level_no, g.level_pos, g.level_size) == (1, 1, 5)
    for _ in range(4):
        g.fire()
    assert (g.level_no, g.level_pos) == (1, 5)
    g.fire(); g.shift()
    assert (g.level_no, g.level_pos, g.level_size) == (2, 1, 5)
    assert Game("T2").level_no == 2
