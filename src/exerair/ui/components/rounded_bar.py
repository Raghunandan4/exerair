import asyncio

import flet as ft


class RoundedBar:
    """Thick rounded progress bar built from a track plus a flex-sized fill."""

    def __init__(self, page, pct, color, track, height=30):
        self._target = max(0.0, min(pct, 1.0))
        self._fill = ft.Container(
            height=height,
            bgcolor=color,
            border_radius=ft.BorderRadius.all(height / 2),
        )
        self._rest = ft.Container(height=height)
        self._row = ft.Row([self._fill, self._rest], spacing=0, height=height)
        self.control = ft.Container(
            height=height,
            bgcolor=track,
            border_radius=ft.BorderRadius.all(height / 2),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=self._row,
        )
        self._set(0.0)
        page.run_task(self._animate)

    def _set(self, frac: float):
        a = int(frac * 1000)
        b = 1000 - a
        self._fill.visible = a > 0
        self._rest.visible = b > 0
        self._fill.expand = max(a, 1)
        self._rest.expand = max(b, 1)

    async def _animate(self, steps: int = 30):
        try:
            for i in range(1, steps + 1):
                f = i / steps
                self._set(self._target * (1 - (1 - f) ** 3))
                self._row.update()
                await asyncio.sleep(0.02)
        except Exception:
            return
