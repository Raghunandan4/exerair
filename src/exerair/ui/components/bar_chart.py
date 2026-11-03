import asyncio

import flet as ft


class GroupedBarChart:
    """Inhale/exhale bars per bucket (either or both), a goal tick per bucket, animated growth."""

    def __init__(
        self,
        buckets,
        *,
        width,
        height,
        mip_color,
        mep_color,
        tick_color,
        text_color,
        label_every=1,
        show_mip=True,
        show_mep=True,
    ):
        series = []
        if show_mip:
            series.append(("mip", mip_color, "inhale"))
        if show_mep:
            series.append(("mep", mep_color, "exhale"))
        if not series:
            series = [("mip", mip_color, "inhale"), ("mep", mep_color, "exhale")]

        n = max(len(buckets), 1)
        slot = width / n
        bar_w = max(3.0, slot * (0.34 if len(series) == 2 else 0.6))

        def val(b, key):
            return b.mip if key == "mip" else b.mep

        top = max([max([val(b, k) for k, _, _ in series] + [b.goal]) for b in buckets] + [1]) * 1.1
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
            bars = []
            for key, color, _ in series:
                bar = mk(color)
                bars.append(bar)
                self._targets.append((bar, val(b, key) / top * height))
            tip = ", ".join(f"{name} {val(b, key)}" for key, _, name in series)
            groups.append(
                ft.Container(
                    width=slot,
                    height=height,
                    tooltip=f"{b.tip}: {tip} reps",
                    content=ft.Stack(
                        [
                            ft.Container(
                                width=slot,
                                height=height,
                                alignment=ft.Alignment.BOTTOM_CENTER,
                                content=ft.Row(
                                    bars,
                                    spacing=1,
                                    tight=True,
                                    alignment=ft.MainAxisAlignment.CENTER,
                                    vertical_alignment=ft.CrossAxisAlignment.END,
                                ),
                            ),
                            ft.Container(
                                width=slot * 0.9,
                                height=2,
                                bgcolor=tick_color,
                                left=slot * 0.05,
                                bottom=b.goal / top * height,
                            ),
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
