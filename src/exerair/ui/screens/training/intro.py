import asyncio

import flet as ft

from exerair.services.history import intro_highlights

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
    """Portrait: highlights drop in, a big READY! message, then the landscape game menu."""
    page = nav.page
    user = nav.state.user
    label, short, accent = MODE_INFO[mode]
    alive = {"v": True}
    highlights = intro_highlights(user, mode)

    def leave(e=None):
        alive["v"] = False
        nav.home()

    # ---------- phase 1: highlights dropping onto the loading screen ----------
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

    # ---------- phase 2: big READY! message ----------
    ready_txt = mono("READY!", 64, AMBER)
    ready_box = ft.Container(
        scale=0.4,
        opacity=0,
        animate_scale=ft.Animation(450, ft.AnimationCurve.EASE_OUT_BACK),
        animate_opacity=ft.Animation(250, ft.AnimationCurve.LINEAR),
        content=ready_txt,
    )
    ready_view = ft.Column(
        [
            ready_box,
            mono(f"{label} MODE", 16, accent),
            mono("Entering the arena...", 12, "#C9A0A0"),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=18,
        expand=True,
    )

    stage = ft.Container(expand=True, content=loading)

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
            heading.value = "ALL SET"
            heading.update()
            await asyncio.sleep(0.6)

            if not alive["v"]:
                return
            stage.content = ready_view
            stage.update()
            await asyncio.sleep(0.05)
            ready_box.scale = 1.0
            ready_box.opacity = 1
            ready_box.update()
            await asyncio.sleep(0.7)
            ready_box.scale = 1.12
            ready_box.update()
            await asyncio.sleep(0.2)
            ready_box.scale = 1.0
            ready_box.update()
            await asyncio.sleep(0.6)

            if alive["v"]:
                nav.game_menu(mode)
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
