from exerair.core.blow_input import BlowInput


class FakeGame:
    def __init__(self, target=35):
        self.phase = "aim"
        self.target = target


def make(direction="E", target=35):
    g = FakeGame(target)
    log = {"press": [], "draw": [], "target": [], "buttons": [], "busy": False}
    b = BlowInput(direction, g, press=log["press"].append, draw=log["draw"].append,
                  is_busy=lambda: log["busy"], set_target=log["target"].append,
                  show_prompt_buttons=log["buttons"].append)
    return b, g, log


def feed(b, values, start=0.0, dt=0.1):
    t = start
    for v in values:
        b.pressure(v, t)
        t += dt
    return t


def test_inhale_is_negative_exhale_is_positive():
    b, g, log = make("I", 35)
    feed(b, [20, 10, -40])
    assert log["press"] == ["up"]
    b, g, log = make("E", 35)
    feed(b, [-50, 40])
    assert log["press"] == ["up"]


def test_hit_fires_once_and_needs_a_release_before_the_next():
    b, g, log = make("E", 35)
    feed(b, [10, 36, 40, 50])
    assert log["press"] == ["up"]
    g.target = 55
    feed(b, [60, 70])                       # still blowing: no second hit
    assert log["press"] == ["up"]
    feed(b, [0.5, 0.0, 58])                 # released, then blew again
    assert log["press"] == ["up", "up"]


def test_weak_breath_is_a_miss_but_a_scored_breath_is_not():
    b, g, log = make("E", 35)
    b.breath("E", 20)
    assert log["press"] == ["right"]
    b, g, log = make("E", 35)
    feed(b, [10, 40])                       # live hit
    b.breath("E", 41)                       # its end-of-breath report
    b.breath("E", 12)                       # a new weak breath afterwards
    assert log["press"] == ["up", "right"]
    b.breath("I", 5)                        # wrong direction is ignored
    assert log["press"] == ["up", "right"]


def test_busy_and_wrong_phase_block_inputs():
    b, g, log = make("E", 35)
    log["busy"] = True
    feed(b, [50, 60])
    b.breath("E", 10)
    assert log["press"] == [] and log["draw"] == []
    log["busy"] = False
    g.phase = "relax"
    b.breath("E", 10)
    assert log["press"] == []


def test_gauge_redraws_on_change_and_returns_to_zero():
    b, g, log = make("E", 100)
    feed(b, [0.2, 3, 3.4, 8, 0])
    assert log["draw"] == [3, 8, 0]


def test_relax_needs_a_sustained_gentle_breath():
    b, g, log = make("E", 50)
    g.phase = "relax"
    t = feed(b, [10] * 15)                  # 1.5 s gentle: not yet
    assert log["press"] == []
    feed(b, [10] * 10, start=t)             # now > 2 s
    assert log["press"] == ["left"]


def test_relax_resets_when_too_hard_or_too_soft():
    b, g, log = make("E", 50)
    g.phase = "relax"
    t = feed(b, [10] * 15)
    t = feed(b, [30], start=t)              # above 40% of 50 = 20: starts over
    t = feed(b, [10] * 15, start=t)
    t = feed(b, [0.5], start=t)             # below the minimum: starts over
    feed(b, [10] * 15, start=t)
    assert log["press"] == []


def test_target_changes_are_sent_to_the_core_once():
    b, g, log = make("E", 35)
    feed(b, [0, 0])
    assert log["target"] == []
    g.target = 55
    feed(b, [0, 0, 0])
    assert log["target"] == [55]


def test_prompt_buttons_follow_the_phase():
    b, g, log = make("E", 35)
    g.phase = "prompt"
    feed(b, [0])
    log["busy"] = True
    feed(b, [0])
    log["busy"] = False
    feed(b, [0])
    g.phase = "aim"
    feed(b, [0])
    assert log["buttons"] == [True, False, True, False]


def test_a_hit_the_live_stream_missed_is_still_scored_from_the_core_peak():
    b, g, log = make("E", 55)
    feed(b, [10, 30, 20, 5])                 # samples never reached 55
    b.breath("E", 62.0)                      # but the core measured 62 at 200 Hz
    assert log["press"] == ["up"]


def test_low_targets_still_have_a_usable_relax_window():
    b, g, log = make("E", 5)
    g.phase = "relax"
    feed(b, [5.0] * 25)                      # 40% of 5 is only 2, the floor lets 5 count as gentle
    assert log["press"] == ["left"]
    b, g, log = make("E", 5)
    g.phase = "relax"
    feed(b, [12.0] * 25)                     # a hard breath is still not gentle
    assert log["press"] == []
