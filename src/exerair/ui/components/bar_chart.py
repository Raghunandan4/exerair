import asyncio

import flet as ft


class GroupedBarChart:
    """Two bars (inhale, exhale) per bucket, a goal tick per bucket, animated growth."""

    def __init__(self, buckets, *, width, height, mip_color, mep_color, tick_color, text_color, label_every=1):
        n = max(len(buckets), 1)
        slot = width / n
        bar_w = max(3.0, slot * 0.34)
        top = max([max(b.mip, b.mep, b.goal) for b in buckets] + [1]) * 1.1
        anim = ft.Animation(700, ft.AnimationCurve.EASE_OUT)
        self._targets = []
        groups = []

        def mk(color):
            return ft.Container(
                width=bar_w,
                height=0,
                bgcolor=color,
                border_radius=ft.BorderRadius.all(bar_w / 2),
                animate=anim,
            )

        for b in buckets:
            mi, me = mk(mip_color), mk(mep_color)
            self._targets += [(mi, b.mip / top * height), (me, b.mep / top * height)]
            tick_y = b.goal / top * height
            groups.append(
                ft.Container(
                    width=slot,
                    height=height,
                    tooltip=f"{b.tip}: inhale {b.mip}, exhale {b.mep} reps",
                    content=ft.Stack(
                        [
                            ft.Container(
                                width=slot,
                                height=height,
                                alignment=ft.Alignment.BOTTOM_CENTER,
                                content=ft.Row(
                                    [mi, me],
                                    spacing=1,
                                    tight=True,
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    vertical_alignment=ft.CrossAxisAlignment.END,
                                ),
                            ),
                            ft.Container(width=slot * 0.9, height=2, bgcolor=tick_color, left=slot * 0.05, bottom=tick_y),
                        ],
                        width=slot,
                        height=height,
                    ),
                )
            )

        labels = []
        i = 0
        while i < len(buckets):
            k = min(label_every, len(buckets) - i)
            labels.append(
                ft.Container(
                    width=slot * k,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(buckets[i].label, size=10, color=text_color, no_wrap=True),
                )
            )
            i += k

        self.control = ft.Column(
            [ft.Row(groups, spacing=0, width=width), ft.Row(labels, spacing=0, width=width)],
            spacing=6,
        )

    async def grow(self):
        try:
            await asyncio.sleep(0.08)
            for bar, h in self._targets:
                bar.height = h
            self.control.update()
        except Exception:
            return
