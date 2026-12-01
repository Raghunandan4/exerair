import math

from exerair.ui.components.baseline_gauge import G_MAX, BaselineGauge, angle_for


def test_angle_runs_over_the_top_from_left_to_right():
    assert angle_for(0) == 180
    assert angle_for(G_MAX / 2) == 270          # straight up
    assert angle_for(G_MAX) == 360
    assert angle_for(-5) == 180 and angle_for(500) == 360


def test_fill_follows_the_value():
    g = BaselineGauge(width=320)
    g.show(0)
    assert g._fill.sweep_angle == 0 and g._num.value == "0"
    g.show(95)
    assert math.isclose(g._fill.sweep_angle, math.pi / 2)
    assert g._num.value == "95"
    g.show(250)
    assert math.isclose(g._fill.sweep_angle, math.pi)


def test_scale_has_the_display_ticks_and_labels():
    g = BaselineGauge(width=320)
    labels = sorted(int(sh.value) for sh in g.canvas.shapes
                    if type(sh).__name__ == "Text" and sh.value and sh.value.isdigit() and sh is not g._num)
    assert labels == [0, 50, 100, 150, 190]
    lines = [sh for sh in g.canvas.shapes if type(sh).__name__ == "Line"]
    assert len(lines) == G_MAX // 10 + 1
