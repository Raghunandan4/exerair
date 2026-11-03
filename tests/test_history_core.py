from datetime import date, timedelta

from exerair.core import history as H
from exerair.core import trophies as T

TODAY = date(2026, 11, 3)


def make(offsets, mip=30, mep=30, mp=40.0, ep=40.0):
    out = {}
    for o in offsets:
        d = TODAY - timedelta(days=o)
        out[d] = H.DayStats(d, mip, mep, mp, ep, 120, 2)
    return out


def test_current_streak_allows_today_not_done_yet():
    assert H.current_streak(make([1, 2, 3]), TODAY, lambda s: s.active) == 3


def test_longest_streak_breaks_on_gap():
    assert H.longest_streak(make([0, 1, 2, 5, 6]), lambda s: s.active) == 3


def test_week_buckets_sum_reps():
    buckets = H.build_buckets("week", make(range(7)), TODAY)
    assert len(buckets) == 7 and all(b.mip == 30 and b.mep == 30 for b in buckets)


def test_trophies_for_a_perfect_week():
    got = {s.trophy.key for s in T.evaluate(make(range(7))) if s.unlocked_on}
    assert {"first_breath", "on_target", "double_ring", "warming_up", "week_warrior", "perfect_week"} <= got
    assert "iron_lungs" not in got and "breath_master" not in got


def test_summary_has_points_and_latest():
    s = T.summarize(T.evaluate(make(range(7))))
    assert s.points > 0 and s.unlocked >= 6 and s.latest is not None


def test_bucket_per_mode_goal_days():
    days = make([0, 1], mip=30, mep=10)
    b = H.build_buckets("week", days, TODAY)
    assert sum(x.mip_days for x in b) == 2
    assert sum(x.mep_days for x in b) == 0
    assert sum(x.goal_days for x in b) == 0
