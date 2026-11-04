import asyncio

import flet as ft

from exerair.services.history import target_cmh2o

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
DIM = "#3A1014"
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}

COUNTDOWN = (5, 4, 3, 2, 1)

# landscape height budget (logical px); must fit the shortest common landscape iPhone
MIN_SCREEN_H = 320
TOP_BAR = 48
TITLE_H = 24
RING = 150
PIPS_H = 12
INFO_H = 14
SPACING = 10


def needed_height() -> int:
    return TOP_BAR + TITLE_H + RING + PIPS_H + INFO_H + 3 * SPACING


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def countdown_view(nav, mode: str) -> ft.Control:
    """Landscape 5-4-3-2-1 after START TRAINING, then the game starts."""
    user = nav.state.user
    label, short, accent = MODE[mode]
    target = target_cmh2o(user, mode)
    alive = {"v": True}
    task = {"t": None}

    async def leave(e=None):
        alive["v"] = False
        try:
            if task["t"] is not None:
                task["t"].cancel()
        except Exception:
            pass
        await asyncio.sleep(0.05)
        try:
            nav.game_menu(mode)
        except Exception as ex:
            nav.toast(f"Couldn't go back: {ex}")

    title = mono("GET READY", 20, AMBER)
    num = mono("5", 84, AMBER)
    num_box = ft.Container(
        scale=1.0,
        animate_scale=ft.Animation(450, ft.AnimationCurve.EASE_OUT_BACK),
        content=num,
    )
    ring = ft.Container(
        width=RING,
        height=RING,
        border_radius=ft.BorderRadius.all(RING / 2),
        border=ft.Border.all(4, accent),
        alignment=ft.Alignment.CENTER,
        content=num_box,
    )
    pips = [ft.Container(width=12, height=12, bgcolor=AMBER) for _ in COUNTDOWN]
    info = mono(
        f"{label} MODE  .  TARGET ~{target} cmH2O" if target else f"{label} MODE",
        12,
        accent,
    )

    async def run():
        try:
            for i, n in enumerate(COUNTDOWN):
                if not alive["v"]:
                    return
                num.value = str(n)
                num.update()
                num_box.scale = 1.6
                num_box.update()
                await asyncio.sleep(0.08)
                num_box.scale = 1.0
                num_box.update()
                pips[i].bgcolor = DIM
                pips[i].update()
                await asyncio.sleep(0.92)
            if not alive["v"]:
                return
            title.value = "GO!"
            title.update()
            num.value = "GO!"
            num.size = 56
            num.update()
            await asyncio.sleep(0.5)
            if alive["v"]:
                nav.game(mode)
        except Exception:
            return

    task["t"] = nav.page.run_task(run)

    top = ft.Row(
        [ft.IconButton(icon=ft.Icons.CLOSE, icon_color="#FFFFFF", on_click=leave), mono(f"{short} TRAINING", 12, accent)],
        height=TOP_BAR,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    center = ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [title, ring, ft.Row(pips, alignment=ft.MainAxisAlignment.CENTER, spacing=8), info],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=SPACING,
        ),
    )
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=4, horizontal=16),
        content=ft.SafeArea(content=ft.Column([top, center], expand=True), expand=True),
    )
