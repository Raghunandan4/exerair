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


def test_struggle_curve_is_a_quick_jolt_that_varies_a_lot():
    from exerair.core.game import struggle_curve

    rng = random.Random(5)
    for t in ALL_TARGETS:
        peak = failed_peak(t, rng=rng)
        frames = struggle_curve(t, peak, rng=rng)
        values = [v for v, _ in frames]
        assert all(0 <= v <= peak for v in values)
        assert max(values) == peak
        assert values[-1] == 0                                  # the breath gives out at the end
        assert 0.4 <= sum(w for _, w in frames) <= 1.4          # a jolt, about a second
        top = values[values.index(max(values)) - 2: values.index(max(values)) + 3]
        assert max(top) - min(top) > peak * 0.05                # swinging around, not parked on one number


def test_struggle_curve_without_fade_ends_on_the_peak():
    from exerair.core.game import struggle_curve

    frames = struggle_curve(75, 66.0, fade=False, rng=random.Random(2))
    assert frames[-1][0] == 66.0
