import asyncio
import math

import flet as ft

from exerair.core import sprites as sp
from exerair.services.history import target_cmh2o

MONO = "monospace"
GOLD = "#E8D9A8"
BRIGHT = "#FFC627"
PANEL = "#0F0F12"
EDGE = "#6B5A2B"
BLOOD = "#B3261E"
BG = ["#0D0204", "#2A0508"]
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}

REPS_PER_KILL = 5
AMMO_MAX = 10
HEALTH = 76
FRONT_X = -0.85
FRONT = {"offset": ft.Offset(FRONT_X, 0.0), "scale": 1.0}
BACK = {"offset": ft.Offset(0.95, -0.2), "scale": 0.62}

# ---- layout budget (logical px). Designed for a normal iPhone in landscape ----
# iPhone 15: 852 x 393 (about 734 x 372 inside the safe area). The HUD must also fit
# the shortest common landscape height, so everything below is sized to stay visible.
MIN_SCREEN_H = 320
PAD_V = 4
GAP = 6
BAR_H = 46
PANEL_W = 128
PANEL_PAD = 8
PANEL_SPACING = 4
GAUGE_H = 84
GAUGE_INNER = GAUGE_H - 4
# title, gauge, value row, "Target 70%", "~80 cmH2O", divider, rep
PANEL_ROWS = (14, GAUGE_H, 22, 12, 12, 2, 18)


def panel_height() -> int:
    return sum(PANEL_ROWS) + PANEL_SPACING * (len(PANEL_ROWS) - 1) + 2 * PANEL_PAD + 4


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def sprite_image(name: str, variant: str = "normal") -> ft.Image:
    s = sp.get(name, variant)
    return ft.Image(
        src=s.b64,
        width=s.width,
        height=s.height,
        filter_quality=ft.FilterQuality.NONE,
        gapless_playback=True,
    )


def fill_overlay(content, alignment) -> ft.Container:
    return ft.Container(left=0, right=0, top=0, bottom=0, alignment=alignment, content=content)


def game_view(nav, mode: str) -> ft.Control:
    """Breath Blaster HUD with a simulated shooting loop. Landscape only."""
    user = nav.state.user
    label, short, accent = MODE[mode]
    target = float(target_cmh2o(user, mode) or 40)
    full_scale = target / 0.7            # gauge top = your best, target mark = 70%
    alive = {"v": True}
    tasks = []
    st = {"phase": "charge", "p": 0.0, "ammo": AMMO_MAX, "reps": 0, "busy": False}

    async def leave(e=None):
        """Stop every animation first, then go back to the game menu."""
        alive["v"] = False
        for t in tasks:
            try:
                t.cancel()
            except Exception:
                pass
        await asyncio.sleep(0.05)
        try:
            nav.game_menu(mode)
        except Exception as ex:
            nav.toast(f"Couldn't exit training: {ex}")

    # ================= scene =================
    scene = ft.Container(
        left=0, right=0, top=0, bottom=0,
        content=ft.Image(
            src=sp.get("scene").b64,
            fit=ft.BoxFit.COVER,
            expand=True,
            filter_quality=ft.FilterQuality.NONE,
        ),
    )
    torch_l, torch_r = sprite_image("flame_a"), sprite_image("flame_b")
    torches = [
        fill_overlay(torch_l, ft.Alignment(-0.93, -0.25)),
        fill_overlay(torch_r, ft.Alignment(0.93, -0.25)),
    ]

    def make_slot(kind: str, pose: dict, hidden: bool = False) -> dict:
        img = sprite_image(kind)
        box = ft.Container(
            content=img,
            offset=pose["offset"],
            scale=pose["scale"],
            opacity=0 if hidden else 1,
            animate_offset=ft.Animation(120, ft.AnimationCurve.EASE_OUT),
            animate_scale=ft.Animation(200, ft.AnimationCurve.EASE_OUT),
            animate_opacity=ft.Animation(300, ft.AnimationCurve.LINEAR),
        )
        return {"kind": kind, "img": img, "box": box, "overlay": fill_overlay(box, ft.Alignment(0, 0.2))}

    slots = {"front": make_slot("demon", FRONT), "back": make_slot("imp", BACK)}
    layer = ft.Stack([slots["back"]["overlay"], slots["front"]["overlay"]], left=0, right=0, top=0, bottom=0)

    gun_box = ft.Container(
        content=sprite_image("gun"),
        offset=ft.Offset(0, 0),
        animate_offset=ft.Animation(90, ft.AnimationCurve.EASE_OUT),
    )
    flash_box = ft.Container(
        content=sprite_image("muzzle"),
        opacity=0,
        scale=0.6,
        animate_opacity=ft.Animation(60, ft.AnimationCurve.LINEAR),
        animate_scale=ft.Animation(90, ft.AnimationCurve.EASE_OUT),
    )

    cue = ft.Container(
        visible=False,
        bgcolor="#0F3D2E",
        border=ft.Border.all(2, "#2DB84D"),
        border_radius=ft.BorderRadius.all(4),
        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
        content=mono("RELAX  .  TAKE A SLOW BREATH", 10, "#7CFFB2"),
    )
    cue_overlay = ft.Container(left=0, right=0, top=6, alignment=ft.Alignment.CENTER, content=cue)

    exit_btn = ft.Container(
        left=6,
        top=6,
        padding=ft.Padding.symmetric(vertical=5, horizontal=10),
        bgcolor=ft.Colors.with_opacity(0.75, "#1A0A0C"),
        border=ft.Border.all(2, "#B3121B"),
        on_click=leave,
        content=ft.Row([ft.Icon(ft.Icons.CLOSE, color="#FF5E5E", size=14), mono("EXIT TRAINING", 10)], spacing=5),
    )
    preview_tag = ft.Container(right=6, top=6, content=mono("UI PREVIEW", 9, GOLD))

    viewport = ft.Container(
        expand=True,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Stack(
            [
                scene,
                *torches,
                layer,
                fill_overlay(gun_box, ft.Alignment(0, 1.0)),
                fill_overlay(flash_box, ft.Alignment(0, 0.12)),
                cue_overlay,
                preview_tag,
                exit_btn,  # last, so nothing sits on top of it
            ],
            expand=True,
        ),
    )

    # ================= right panel: Breath Pressure =================
    num = mono("0", 18)
    fill = ft.Container(
        left=0, right=0, bottom=0, height=0, bgcolor=BLOOD,
        animate=ft.Animation(120, ft.AnimationCurve.LINEAR),
    )
    target_line = ft.Container(left=0, right=0, bottom=GAUGE_INNER * 0.7, height=3, bgcolor=BRIGHT)
    gauge = ft.Container(
        width=38,
        height=GAUGE_H,
        border=ft.Border.all(2, GOLD),
        border_radius=ft.BorderRadius.all(8),
        bgcolor="#2A0A10",
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Stack([fill, target_line], width=34, height=GAUGE_INNER),
    )
    rep_txt = mono(f"Rep 0/{REPS_PER_KILL}", 14)
    gauge_col = ft.Column(
        [
            ft.Row([gauge], alignment=ft.MainAxisAlignment.CENTER),
            ft.Row(
                [num, mono("cmH2O", 9, GOLD)],
                alignment=ft.MainAxisAlignment.CENTER,
                vertical_alignment=ft.CrossAxisAlignment.END,
                spacing=4,
            ),
        ],
        spacing=PANEL_SPACING,
    )
    panel = ft.Container(
        width=PANEL_W,
        padding=PANEL_PAD,
        bgcolor=PANEL,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        content=ft.Column(
            [
                mono("Breath Pressure", 11, GOLD, text_align=ft.TextAlign.CENTER),
                gauge_col,
                mono("Target 70%", 10, BRIGHT, text_align=ft.TextAlign.CENTER),
                mono(f"~{target:.0f} cmH2O", 9, GOLD, text_align=ft.TextAlign.CENTER),
                ft.Container(height=2, bgcolor=EDGE),
                ft.Row([rep_txt], alignment=ft.MainAxisAlignment.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=PANEL_SPACING,
            scroll=ft.ScrollMode.AUTO,   # safety net only; the layout budget keeps it visible
        ),
    )

    # ================= bottom bar: health + ammo =================
    hearts_on = round(HEALTH / 20)
    health_panel = ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
        bgcolor=PANEL,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.FAVORITE, color=BLOOD, size=26),
                ft.Column([mono("Health", 10, GOLD), mono(f"{HEALTH}%", 14)], spacing=0),
                ft.Row(
                    [ft.Icon(ft.Icons.FAVORITE if i < hearts_on else ft.Icons.FAVORITE_BORDER, color=BLOOD, size=12) for i in range(5)],
                    spacing=2,
                ),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    def bullet(filled=True):
        return ft.Container(
            width=6,
            height=18,
            bgcolor="#E0B04A" if filled else "#3A3320",
            border_radius=ft.BorderRadius(top_left=3, top_right=3, bottom_left=0, bottom_right=0),
        )

    bullets = [bullet() for _ in range(AMMO_MAX)]
    ammo_txt = mono(f"{AMMO_MAX}/{AMMO_MAX}", 14)
    ammo_row = ft.Row(
        [bullet(), ft.Column([mono("Ammo", 10, GOLD), ammo_txt], spacing=0), ft.Row(bullets, spacing=3)],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    ammo_panel = ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
        bgcolor=PANEL,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        content=ammo_row,
    )
    bottom_bar = ft.Row([health_panel, ammo_panel], spacing=GAP, height=BAR_H)

    # ================= HUD updates =================
    def set_ammo(n: int):
        for i, b in enumerate(bullets):
            b.bgcolor = "#E0B04A" if i < n else "#3A3320"
        ammo_txt.value = f"{n}/{AMMO_MAX}"
        ammo_panel.update()

    def set_rep(n: int):
        rep_txt.value = f"Rep {n}/{REPS_PER_KILL}"
        rep_txt.update()

    def draw_pressure(p: float):
        fill.height = GAUGE_INNER * min(p / full_scale, 1.0)
        num.value = f"{p:.0f}"
        gauge_col.update()

    # ================= effects =================
    async def kill_fx():
        f, b = slots["front"], slots["back"]
        f["box"].animate_offset = ft.Animation(450, ft.AnimationCurve.EASE_IN)
        f["box"].opacity = 0
        f["box"].offset = ft.Offset(FRONT_X, 0.35)
        f["box"].scale = 0.85
        f["box"].update()
        await asyncio.sleep(0.5)
        b["box"].animate_offset = ft.Animation(550, ft.AnimationCurve.EASE_IN_OUT)
        b["box"].animate_scale = ft.Animation(550, ft.AnimationCurve.EASE_IN_OUT)
        b["box"].offset = FRONT["offset"]
        b["box"].scale = 1.0
        b["box"].update()
        await asyncio.sleep(0.6)
        fresh = make_slot("demon" if b["kind"] == "imp" else "imp", BACK, hidden=True)
        slots["front"], slots["back"] = b, fresh
        layer.controls = [fresh["overlay"], b["overlay"]]
        layer.update()
        await asyncio.sleep(0.05)
        fresh["box"].opacity = 1
        fresh["box"].update()
        b["box"].animate_offset = ft.Animation(120, ft.AnimationCurve.EASE_OUT)
        b["box"].animate_scale = ft.Animation(200, ft.AnimationCurve.EASE_OUT)
        st["reps"] = 0
        set_rep(0)

    async def shot_fx(kill: bool):
        try:
            f = slots["front"]
            flash_box.opacity, flash_box.scale = 1, 1.0
            gun_box.offset = ft.Offset(0, 0.10)
            flash_box.update()
            gun_box.update()
            await asyncio.sleep(0.07)
            flash_box.opacity, flash_box.scale = 0, 0.6
            gun_box.offset = ft.Offset(0, 0)
            flash_box.update()
            gun_box.update()
            f["img"].src = sp.get(f["kind"], "flash").b64
            f["img"].update()
            for dx in (0.07, -0.07, 0.04, 0.0):
                f["box"].offset = ft.Offset(FRONT_X + dx, 0.0)
                f["box"].update()
                await asyncio.sleep(0.05)
            f["img"].src = sp.get(f["kind"]).b64
            f["img"].update()
            if kill and alive["v"]:
                await kill_fx()
        except Exception:
            pass
        finally:
            st["busy"] = False

    async def flicker():
        try:
            a, b = sp.get("flame_a").b64, sp.get("flame_b").b64
            flip = False
            while alive["v"]:
                await asyncio.sleep(0.22)
                flip = not flip
                torch_l.src, torch_r.src = (b, a) if flip else (a, b)
                torch_l.update()
                torch_r.update()
        except Exception:
            return

    async def preview():
        """Simulated breathing: charge -> fire -> ... -> ammo empty -> relax -> refill."""
        try:
            relax = 0
            while alive["v"]:
                await asyncio.sleep(0.1)
                if not alive["v"]:
                    return
                if st["busy"]:
                    continue
                if st["phase"] == "charge":
                    st["p"] += target * 0.07
                    if st["p"] >= target:
                        st["p"] = 0.0
                        st["ammo"] -= 1
                        st["reps"] += 1
                        set_ammo(st["ammo"])
                        set_rep(st["reps"])
                        st["busy"] = True
                        kill = st["reps"] >= REPS_PER_KILL
                        tasks.append(nav.page.run_task(shot_fx, kill))
                        if st["ammo"] == 0:
                            st["phase"], relax = "relax", 0
                            cue.visible = True
                            cue.update()
                else:
                    relax += 1
                    st["p"] = target * 0.2 * (1 + math.sin(relax / 4)) / 2
                    if relax % 6 == 0 and st["ammo"] < AMMO_MAX:
                        st["ammo"] += 1
                        set_ammo(st["ammo"])
                    if st["ammo"] == AMMO_MAX and relax > 36:
                        st["phase"], st["p"] = "charge", 0.0
                        cue.visible = False
                        cue.update()
                draw_pressure(st["p"])
        except Exception:
            return

    tasks.append(nav.page.run_task(preview))
    tasks.append(nav.page.run_task(flicker))

    body = ft.Column(
        [ft.Row([viewport, panel], expand=True, spacing=GAP), bottom_bar],
        expand=True,
        spacing=GAP,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=PAD_V, horizontal=8),
        content=ft.SafeArea(content=body, expand=True),
    )
