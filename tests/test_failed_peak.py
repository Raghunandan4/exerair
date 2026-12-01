import random

from exerair.core.game import TIERS, failed_peak

ALL_TARGETS = TIERS["T1"] + TIERS["T2"]


def test_always_below_target_and_positive():
    rng = random.Random(7)
    for t in ALL_TARGETS:
        for _ in range(200):
            v = failed_peak(t, rng=rng)
            assert 0 < v < t


def test_respects_floor():
    rng = random.Random(3)
    for _ in range(200):
        v = failed_peak(75, floor=55, rng=rng)
        assert 55 < v < 75


def test_repeated_misses_differ():
    rng = random.Random(11)
    for t in (35, 90, 150, 190):
        last = None
        seen = []
        for _ in range(30):
            v = failed_peak(t, last=last, rng=rng)
            if last is not None:
                assert abs(v - last) >= max(1.0, t * 0.05)
            seen.append(round(v))
            last = v
        assert len(set(seen)) > 5
