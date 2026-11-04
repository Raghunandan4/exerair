import asyncio

import flet as ft

from exerair.services.history import intro_highlights, target_cmh2o

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
MODE_INFO = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
ICONS = {
    "last": ft.Icons.HISTORY,
    "best": ft.Icons.MILITARY_TECH,
    "today": ft.Icons.TODAY,
    "trophy": ft.Icons.EMOJI_EVENTS,
    "streak": ft.Icons.LOCAL_FIRE_DEPARTMENT,
}


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def intro_view(nav, mode: str) -> ft.Control:
    page = nav.page
    user = nav.state.user
    label, short, accent = MODE_INFO[mode]
    alive = {"v": True}
    highlights = intro_highlights(user, mode)
    target = target_cmh2o(user, mode)

    def leave(e=None):
        alive["v"] = False
        nav.home()

    # ---------- phase 1: game loading ----------
    segs = [ft.Container(expand=True, height=14, bgcolor="#3A1014") for _ in range(20)]
    seg_row = ft.Row(segs, spacing=3)
    heading = mono("GAME LOADING", 26, AMBER)

    def card(h):
        return ft.Container(
            offset=ft.Offset(0, -6),
            opacity=0,
            animate_offset=ft.Animation(800, ft.AnimationCurve.BOUNCE_OUT),
            animate_opacity=ft.Animation(250, ft.AnimationCurve.LINEAR),
            bgcolor="#1A0A0C",
            border=ft.Border.all(2, accent),
            border_radius=ft.BorderRadius.all(4),
            padding=12,
            content=ft.Row(
                [
                    ft.Icon(ICONS.get(h.kind, ft.Icons.STAR), color=accent, size=30),
                    ft.Column(
                        [mono(h.title.upper(), 10, "#C9A0A0"), mono(h.value, 20), mono(h.sub, 11, "#C9A0A0")],
                        spacing=1,
                        expand=True,
                    ),
                ],
                spacing=12,
            ),
        )

    cards = [card(h) for h in highlights]
    loading = ft.Column(
        [heading, seg_row, ft.Container(height=8), ft.Column(cards, spacing=10)],
        spacing=14,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    # ---------- phase 2: countdown ----------
    num = mono("5", 130, AMBER)
    num_box = ft.Container(
        scale=1.0, animate_scale=ft.Animation(450, ft.AnimationCurve.EASE_OUT_BACK), content=num
    )
    ring = ft.Container(
        width=240,
        height=240,
        border_radius=ft.BorderRadius.all(120),
        border=ft.Border.all(4, accent),
        alignment=ft.Alignment.CENTER,
        content=num_box,
    )
    pips = [ft.Container(width=14, height=14, bgcolor=AMBER) for _ in range(5)]
    countdown = ft.Column(
        [
            mono("GET READY", 24, AMBER),
            ring,
            ft.Row(pips, alignment=ft.MainAxisAlignment.CENTER, spacing=8),
            mono(f"{label} MODE", 14, accent),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=22,
    )

    # ---------- phase 3: game first page ----------
    press = ft.Container(
        opacity=1,
        animate_opacity=ft.Animation(300, ft.AnimationCurve.LINEAR),
        content=mono("- PRESS START -", 16, "#FFFFFF"),
    )

    def title_page():
        shadow = ft.Container(left=4, top=4, width=320, content=mono("BREATH\nBLASTER", 46, "#7A0A12", text_align=ft.TextAlign.CENTER))
        main = ft.Container(left=0, top=0, width=320, content=mono("BREATH\nBLASTER", 46, AMBER, text_align=ft.TextAlign.CENTER))
        target_line = f"TARGET  ~{target} cmH2O (70% OF BEST)" if target else "TARGET  SET AFTER YOUR FIRST SESSION"
        panel = ft.Container(
            bgcolor="#1A0A0C",
            border=ft.Border.all(2, accent),
            border_radius=ft.BorderRadius.all(4),
            padding=14,
            content=ft.Column(
                [
                    mono(f"MODE    {label} ({short})", 13, accent),
                    mono(target_line, 13),
                    mono("PAD     D-PAD MOVE  A SHOOT", 13),
                ],
                spacing=6,
            ),
        )
        start_btn = ft.Container(
            bgcolor=AMBER,
            border=ft.Border.all(3, "#7A5200"),
            padding=ft.Padding.symmetric(vertical=16, horizontal=24),
            alignment=ft.Alignment.CENTER,
            on_click=lambda e: nav.toast("The game itself is the next step"),
            content=mono("START TRAINING", 20, "#1A0A0C"),
        )
        return ft.Column(
            [
                ft.Container(height=6),
                ft.Row([ft.Container(width=320, height=120, content=ft.Stack([shadow, main]))], alignment=ft.MainAxisAlignment.CENTER),
                mono("A BREATH-POWERED SHOOTER  .  DEMO", 11, "#C9A0A0", text_align=ft.TextAlign.CENTER),
                ft.Row(
                    [
                        ft.Icon(ft.Icons.WHATSHOT, color="#FF5E3A", size=32),
                        ft.Icon(ft.Icons.SPORTS_ESPORTS, color=AMBER, size=32),
                        ft.Icon(ft.Icons.WHATSHOT, color="#FF5E3A", size=32),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=16,
                ),
                ft.Row([press], alignment=ft.MainAxisAlignment.CENTER),
                panel,
                ft.Container(expand=True),
                start_btn,
            ],
            expand=True,
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )

    stage = ft.Container(expand=True, content=loading)

    async def blink():
        try:
            while alive["v"]:
                press.opacity = 0 if press.opacity == 1 else 1
                press.update()
                await asyncio.sleep(0.6)
        except Exception:
            return

    async def sequence():
        try:
            await asyncio.sleep(0.5)
            per = len(segs) // len(cards)
            filled = 0
            for c in cards:
                if not alive["v"]:
                    return
                c.offset = ft.Offset(0, 0)
                c.opacity = 1
                c.update()
                for _ in range(per):
                    segs[filled].bgcolor = accent
                    filled += 1
                    seg_row.update()
                    await asyncio.sleep(0.12)
                await asyncio.sleep(0.45)
            while filled < len(segs):
                segs[filled].bgcolor = accent
                filled += 1
                seg_row.update()
                await asyncio.sleep(0.05)
            heading.value = "READY"
            heading.update()
            await asyncio.sleep(0.7)

            stage.content = countdown
            stage.update()
            for i, n in enumerate((5, 4, 3, 2, 1)):
                if not alive["v"]:
                    return
                num.value = str(n)
                num.update()
                num_box.scale = 1.6
                num_box.update()
                await asyncio.sleep(0.08)
                num_box.scale = 1.0
                num_box.update()
                pips[i].bgcolor = "#3A1014"
                pips[i].update()
                await asyncio.sleep(0.92)

            if not alive["v"]:
                return
            stage.content = title_page()
            stage.update()
            await blink()
        except Exception:
            return

    page.run_task(sequence)

    top = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.CLOSE, icon_color="#FFFFFF", on_click=leave),
            mono(f"{short} TRAINING", 14, accent),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    body = ft.Column([top, stage], expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=8, horizontal=18),
        content=ft.SafeArea(content=body, expand=True),
    )
