"""Half-circle pressure gauge, 0 - 190 cmH2O.

A copy of the display's Baseline screen dial (ExerAirDisplay, BaselineScreen) so the phone and the
device look the same: a round-ended track over the top, filled from the left end up to the reading,
a tick every 10 cmH2O (longer and labelled at 0, 50, 100, 150 and 190), and the reading in the middle.
New readings ease in over 700 ms (ease-out), like the display's Tween.
"""
import asyncio
import math

import flet as ft
import flet.canvas as cv

G_MAX = 190                 # top of the scale, cmH2O
R1, R0 = 160, 128           # the display's outer / inner track radius (its dial is drawn at this size)
EASE_MS = 700


def angle_for(value: float) -> float:
    """Gauge angle in degrees for a value: 180 (left end) to 360 (right end), clockwise over the top."""
    v = 0.0 if value < 0 else G_MAX if value > G_MAX else value
    return 180.0 + 180.0 * v / G_MAX


def _ease_out_cubic(t: float) -> float:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    u = 1 - t
    return 1 - u * u * u


class BaselineGauge:
    def __init__(self, width: float = 330, color: str = "#27E0FF", text: str = "#FFFFFF",
                 muted: str = "#C9A0A0", font_family=None):
        self.color = color
        s = (width / 2 - 4) / R1                            # scale the display's dial to this width
        self.r1, self.r0 = R1 * s, R0 * s
        self.rm = (self.r0 + self.r1) / 2
        self.stroke = self.r1 - self.r0
        cap = self.stroke / 2
        self.cx = width / 2
        self.cy = self.r1 + 4                               # centre of the dial's flat bottom
        height = self.cy + cap + 4
        self.value = 0.0
        self._token = 0

        def paint(col, w, style=ft.PaintingStyle.STROKE, cap_style=ft.StrokeCap.ROUND):
            return ft.Paint(color=col, stroke_width=w, style=style, stroke_cap=cap_style)

        box = dict(x=self.cx - self.rm, y=self.cy - self.rm, width=2 * self.rm, height=2 * self.rm)
        track = cv.Arc(**box, start_angle=math.pi, sweep_angle=math.pi,
                       paint=paint(ft.Colors.with_opacity(0.18, color), self.stroke))
        self._fill = cv.Arc(**box, start_angle=math.pi, sweep_angle=0,
                            paint=paint(ft.Colors.TRANSPARENT, self.stroke))

        shapes = [track, self._fill]
        for t in range(0, G_MAX + 1, 10):                   # scale
            major = t % 50 == 0 or t == G_MAX
            a = angle_for(t)
            x0, y0 = self._polar(a, self.r0 - (14 if major else 8) * s)
            x1, y1 = self._polar(a, self.r0 - 3 * s)
            shapes.append(cv.Line(x0, y0, x1, y1, paint=paint(text if major else muted, 2.2 if major else 1.2,
                                                              cap_style=ft.StrokeCap.BUTT)))
            if major:
                lx, ly = self._polar(a, self.r0 - 30 * s)
                shapes.append(cv.Text(lx, ly, str(t), alignment=ft.Alignment.CENTER,
                                      style=ft.TextStyle(size=max(10, 12 * s), color=muted,
                                                         weight=ft.FontWeight.W_600, font_family=font_family)))

        self._num = cv.Text(self.cx, self.cy - 44 * s, "0", alignment=ft.Alignment.CENTER,
                            style=ft.TextStyle(size=44 * s, color=text, weight=ft.FontWeight.BOLD,
                                               font_family=font_family))
        unit = cv.Text(self.cx, self.cy - 10 * s, "cmH2O", alignment=ft.Alignment.CENTER,
                       style=ft.TextStyle(size=max(11, 14 * s), color=muted, weight=ft.FontWeight.W_600,
                                          font_family=font_family))
        shapes += [self._num, unit]
        self.canvas = cv.Canvas(shapes=shapes, width=width, height=height)
        self.control = self.canvas

    def _polar(self, deg: float, r: float):
        a = math.radians(deg)
        return self.cx + math.cos(a) * r, self.cy + math.sin(a) * r

    def _paint_value(self, v: float) -> None:
        self.value = v
        if v > 0.5:
            self._fill.sweep_angle = math.radians(angle_for(v) - 180.0)
            self._fill.paint.color = self.color
        else:
            self._fill.sweep_angle = 0
            self._fill.paint.color = ft.Colors.TRANSPARENT
        self._num.value = f"{max(v, 0):.0f}"
        try:
            self.canvas.update()
        except Exception:                                   # not on the page (yet / any more)
            pass

    def show(self, v: float) -> None:
        """Jump straight to a value (live pressure, simulated breath frames). Stops any easing."""
        self._token += 1
        self._paint_value(float(v))

    async def ease_to(self, v: float, ms: int = EASE_MS) -> None:
        """Ease from the shown value to `v` (ease-out cubic), like the display's val.go(v, 700, 1)."""
        self._token += 1
        token, start, target = self._token, self.value, float(v)
        frames = max(1, int(ms / 20))
        for i in range(1, frames + 1):
            if token != self._token:
                return                                      # a newer reading took over
            self._paint_value(start + (target - start) * _ease_out_cubic(i / frames))
            await asyncio.sleep(ms / 1000 / frames)
