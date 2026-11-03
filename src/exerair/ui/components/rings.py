import asyncio

import flet as ft


class ActivityRings:
    """Two concentric progress rings that fill with an ease-out animation."""

    def __init__(self, page, outer_pct, inner_pct, size, stroke, outer_color, inner_color):
        gap = stroke + 6
        inner_size = size - 2 * gap

        def ring(sz, color):
            return ft.ProgressRing(
                value=0,
                width=sz,
                height=sz,
                stroke_width=stroke,
                color=color,
                bgcolor=ft.Colors.with_opacity(0.18, color),
                stroke_cap=ft.StrokeCap.ROUND,
            )

        self.outer = ring(size, outer_color)
        self.inner = ring(inner_size, inner_color)
        self._targets = (min(outer_pct, 1.0), min(inner_pct, 1.0))
        self.control = ft.Stack(
            [self.outer, self.inner],
            width=size,
            height=size,
            alignment=ft.Alignment.CENTER,
        )
        page.run_task(self._animate)

    async def _animate(self, steps: int = 30):
        try:
            for i in range(1, steps + 1):
                f = i / steps
                eased = 1 - (1 - f) ** 3
                self.outer.value = self._targets[0] * eased
                self.inner.value = self._targets[1] * eased
                self.outer.update()
                self.inner.update()
                await asyncio.sleep(0.02)
        except Exception:
            return
