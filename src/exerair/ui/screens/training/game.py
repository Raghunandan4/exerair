import asyncio
import math

import flet as ft

from exerair.services.history import target_cmh2o

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
DIM = "#3A1014"
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
AMMO = 6
METER_W = 250


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def game_view(nav, mode: str) -> ft.Control:
    """HUD layout preview. The real game view replaces the placeholder later."""
    user = nav.state.user
    label, short, accent = MODE[mode]
    target = float(target_cmh2o(user, mode) or 40)
    scale = target * 1.4
    alive = {"v": True}
    task = {"t": None}

    async def leave(e=None):
        """Stop the simulation first, then go back to the game menu."""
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
            nav.toast(f"Couldn't exit training: {ex}")

    # ---- top ----
    exit_btn = ft.Container(
        left=0,
        top=0,
        padding=ft.Padding.symmetric(vertical=10, horizontal=14),
        bgcolor="#1A0A0C",
        border=ft.Border.all(2, "#B3121B"),
        on_click=leave,
        content=ft.Row([ft.Icon(ft.Icons.CLOSE, color="#FF5E5E", size=16), mono("EXIT TRAINING", 12)], spacing=6),
    )
    target_txt = ft.Container(
        left=0, right=0, top=6, alignment=ft.Alignment.CENTER,
        content=mono(f"{short}  TARGET {target:.0f} cmH2O", 14, AMBER),
    )

    # ---- game view placeholder ----
    viewport = ft.Container(
        left=0, right=0, top=48, bottom=110,
        border=ft.Border.all(2, DIM),
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            [
                ft.Icon(ft.Icons.BUG_REPORT, color="#6A1A22", size=56),
                mono("GAME VIEW", 18, "#6A1A22"),
                mono("UI PREVIEW - METER, AMMO AND CUES ARE SIMULATED", 10, "#6A1A22"),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        ),
    )

    # ---- pressure meter (one update per tick) ----
    num = mono("0", 34)
    fill = ft.Container(width=0, height=18, bgcolor=accent)
    tick = ft.Container(left=METER_W * target / scale, width=3, height=18, bgcolor=AMBER)
    meter_col = ft.Column(
        [
            mono("PRESSURE", 10, "#C9A0A0"),
            ft.Row([num, mono("cmH2O", 12, "#C9A0A0")], vertical_alignment=ft.CrossAxisAlignment.END, spacing=6),
            ft.Stack([ft.Container(width=METER_W, height=18, bgcolor=DIM), fill, tick], width=METER_W, height=18),
        ],
        spacing=4,
    )
    meter = ft.Container(left=0, bottom=0, content=meter_col)

    # ---- ammo + relax cue ----
    pips = [ft.Container(width=16, height=26, bgcolor=AMBER) for _ in range(AMMO)]
    pips_row = ft.Row(pips, spacing=5, alignment=ft.MainAxisAlignment.CENTER)
    cue = ft.Container(
        visible=False,
        bgcolor="#0F3D2E",
        border=ft.Border.all(2, "#2DB84D"),
        padding=ft.Padding.symmetric(vertical=6, horizontal=14),
        content=mono("RELAX  .  TAKE A SLOW BREATH", 12, "#7CFFB2"),
    )
    ammo_col = ft.Column(
        [cue, mono("AMMO", 10, "#C9A0A0"), pips_row],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=4,
        tight=True,
    )
    ammo_box = ft.Container(left=0, right=0, bottom=0, alignment=ft.Alignment.CENTER, content=ammo_col)

    # ---- d-pad ----
    def key(icon):
        return ft.Container(
            width=34, height=34, bgcolor=DIM, alignment=ft.Alignment.CENTER,
            content=ft.Icon(icon, color="#FFFFFF", size=18),
        )

    spacer = lambda: ft.Container(width=34, height=34)
    up = key(ft.Icons.KEYBOARD_ARROW_UP)
    dpad = ft.Container(
        right=0, bottom=0,
        content=ft.Column(
            [
                mono("D-PAD UP = FIRE", 10, "#C9A0A0"),
                ft.Row([spacer(), up, spacer()], spacing=2),
                ft.Row([key(ft.Icons.KEYBOARD_ARROW_LEFT), ft.Container(width=34, height=34, bgcolor="#240A0D"), key(ft.Icons.KEYBOARD_ARROW_RIGHT)], spacing=2),
                ft.Row([spacer(), key(ft.Icons.KEYBOARD_ARROW_DOWN), spacer()], spacing=2),
            ],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    def set_pips(n):
        for i, pip in enumerate(pips):
            pip.bgcolor = AMBER if i < n else DIM
        pips_row.update()

    def draw(p):
        fill.width = METER_W * min(p / scale, 1.0)
        num.value = f"{p:.0f}"
        meter_col.update()

    async def preview():
        """Simulated breathing: charge -> fire -> ... -> ammo empty -> relax cue -> refill."""
        try:
            phase, p, ammo, relax, flash = "charge", 0.0, AMMO, 0, 0
            while alive["v"]:
                await asyncio.sleep(0.1)
                if not alive["v"]:
                    return
                if flash:
                    flash -= 1
                    if flash == 0:
                        up.bgcolor = DIM
                        up.update()
                if phase == "charge":
                    p += target * 0.07
                    if p >= target:
                        ammo -= 1
                        set_pips(ammo)
                        up.bgcolor = AMBER
                        up.update()
                        flash = 2
                        p = 0.0
                        if ammo == 0:
                            phase, relax = "relax", 0
                            cue.visible = True
                            ammo_col.update()
                else:
                    relax += 1
                    p = target * 0.2 * (1 + math.sin(relax / 4)) / 2
                    if relax % 6 == 0 and ammo < AMMO:
                        ammo += 1
                        set_pips(ammo)
                    if ammo == AMMO and relax > 36:
                        phase, p = "charge", 0.0
                        cue.visible = False
                        ammo_col.update()
                draw(p)
        except Exception:
            return

    task["t"] = nav.page.run_task(preview)

    # exit button goes LAST so nothing can sit on top of it
    stack = ft.Stack([viewport, target_txt, meter, ammo_box, dpad, exit_btn], expand=True)
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=6, horizontal=16),
        content=ft.SafeArea(content=stack, expand=True),
    )
