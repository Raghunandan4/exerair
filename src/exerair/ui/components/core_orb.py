import asyncio

import flet as ft

from exerair.ui.components.core_logo import core_logo

STATE_COLOR = {"connected": "#2DB84D", "failed": "#E4572E"}
AMPLITUDE = {"idle": 0.10, "connecting": 0.20, "connected": 0.04, "failed": 0.0}


class CoreOrb:
    """Tappable core logo surrounded by pulsing rings that reflect connection state."""

    def __init__(self, page, accent: str, on_tap, state: str = "idle"):
        self.accent = accent
        self.state = state
        self._ops = (0.55, 0.35, 0.18)
        self.rings = [
            ft.Container(
                width=s,
                height=s,
                border_radius=ft.BorderRadius.all(s / 2),
                scale=1.0,
                animate_scale=ft.Animation(1800, ft.AnimationCurve.EASE_IN_OUT),
            )
            for s in (190, 232, 274)
        ]
        self.badge = ft.Container(
            left=198,
            top=198,
            width=44,
            height=44,
            border_radius=ft.BorderRadius.all(22),
            alignment=ft.Alignment.CENTER,
            border=ft.Border.all(3, "#FFFFFF"),
            visible=False,
        )
        center = ft.Container(
            width=160,
            height=160,
            border_radius=ft.BorderRadius.all(80),
            bgcolor="#FFF4D6",
            border=ft.Border.all(4, accent),
            alignment=ft.Alignment.CENTER,
            content=core_logo(104),
            on_click=on_tap,
        )
        self.control = ft.Stack(
            [*self.rings, center, self.badge],
            width=300,
            height=300,
            alignment=ft.Alignment.CENTER,
        )
        self._paint()
        page.run_task(self._pulse)

    def _paint(self):
        color = STATE_COLOR.get(self.state, self.accent)
        width = 3 if self.state == "connecting" else 2
        for ring, op in zip(self.rings, self._ops):
            strength = min(op + 0.25, 0.9) if self.state == "connected" else op
            ring.border = ft.Border.all(width, ft.Colors.with_opacity(strength, color))
        self.badge.visible = self.state in ("connected", "failed")
        self.badge.bgcolor = STATE_COLOR.get(self.state, "#2DB84D")
        icon = ft.Icons.CHECK if self.state == "connected" else ft.Icons.PRIORITY_HIGH
        self.badge.content = ft.Icon(icon, size=26, color="#FFFFFF")

    def set_state(self, state: str):
        self.state = state
        self._paint()
        self.control.update()

    async def _pulse(self):
        big = False
        while True:
            big = not big
            amp = AMPLITUDE[self.state]
            duration = 800 if self.state == "connecting" else 1800
            try:
                for i, ring in enumerate(self.rings):
                    ring.animate_scale = ft.Animation(duration, ft.AnimationCurve.EASE_IN_OUT)
                    ring.scale = (1 + amp + 0.06 * i) if big else 1.0
                    ring.update()
            except Exception:
                return
            await asyncio.sleep(duration / 1000)
