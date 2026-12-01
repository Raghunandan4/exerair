import asyncio

import flet as ft

from exerair.core import monsters as mons
from exerair.core import sprites as sp
from exerair.core.game import AMMO_SLOTS, TIERS, Game, failed_peak, struggle_curve
from exerair.services import live as live_svc
from exerair.services.game import save_run

MONO = "monospace"
GOLD = "#E8D9A8"
BRIGHT = "#FFC627"
PANEL = "#0F0F12"
EDGE = "#6B5A2B"
BLOOD = "#B3261E"
DIM = "#3A1014"
BG = ["#0D0204", "#2A0508"]
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
KEYMAP = {"arrowup": "up", "arrowright": "right", "arrowleft": "left", "w": "up", "d": "right", "a": "left"}
# the core's D-pad (BTN,<name>,1 over Bluetooth) does the same as the arrow keys
CORE_BUTTONS = {"UP": "up", "RIGHT": "right", "LEFT": "left"}

# ---- target track: five slots, only the middle three are visible ----
# rel: -2 off-screen left | -1 previous target | 0 in front of the gun | +1 next target | +2 off-screen right
SPRITE_SCALE = 2.4
MON_W, MON_H = int(mons.W * SPRITE_SCALE), int(mons.H * SPRITE_SCALE)     # 115 x 153
POS_X = {-2: -1.7, -1: -0.62, 0: 0.0, 1: 0.62, 2: 1.7}
POS_Y = {-2: 0.0, -1: 0.0, 0: -0.05, 1: 0.0, 2: 0.0}
SCALE = {-2: 0.5, -1: 0.62, 0: 1.0, 1: 0.62, 2: 0.5}
OPACITY = {-2: 0.0, -1: 0.9, 0: 1.0, 1: 0.9, 2: 0.0}
ROTATE_MS = 450

# ---- layout budget (logical px). Designed for a normal iPhone in landscape ----
MIN_SCREEN_H = 320
PAD_V = 4
GAP = 6
BAR_H = 46
PANEL_W = 128
PANEL_PAD = 8
PANEL_SPACING = 4
GAUGE_H = 84
GAUGE_INNER = GAUGE_H - 4
# title, gauge, value row, target line, time line, divider, level
PANEL_ROWS = (14, GAUGE_H, 22, 14, 12, 2, 18)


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
    """Breath Blaster. UP = reached the target, RIGHT = could not reach, LEFT = relaxed breath."""
    page = nav.page
    user = nav.state.user
    label, short, accent = MODE[mode]
    game = Game(nav.state.tier, start_target=(getattr(nav.state, "start_targets", None) or {}).get(mode))
    alive = {"v": True}
    tasks = []
    st = {"busy": False}

    def scale_max() -> float:
        """Gauge full scale follows the current level, so Level 1 targets are not squashed."""
        return max(TIERS[game.tier_name]) * 1.05

    def stop_all():
        alive["v"] = False
        page.on_keyboard_event = None
        live_svc.clear(user.id)
        for t in tasks:
            try:
                t.cancel()
            except Exception:
                pass

    async def leave(e=None):
        """Exit training: stop everything, back to the game menu (run is not scored)."""
        stop_all()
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

    # ---- the target track: previous | current | next, every monster its own colour ----
    track = {}                                   # ladder position -> slot dict

    def monster_kind(idx: int) -> str:
        return mons.KINDS[idx % len(mons.KINDS)]

    def make_slot(idx: int, rel: int) -> dict:
        kind = monster_kind(idx)
        img = ft.Image(
            src=mons.src(kind),
            width=MON_W,
            height=MON_H,
            fit=ft.BoxFit.CONTAIN,
            filter_quality=ft.FilterQuality.NONE,
            gapless_playback=True,
        )
        tag = mono(f"{game.ladder[idx]}", 11, GOLD)
        box = ft.Container(
            # tight: the column is only as tall as the monster + label, so it sits centred
            content=ft.Column(
                [img, tag], spacing=2, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            scale=SCALE[rel],
            opacity=OPACITY[rel],
            offset=ft.Offset(0, 0),
            animate_scale=ft.Animation(ROTATE_MS, ft.AnimationCurve.EASE_IN_OUT),
            animate_opacity=ft.Animation(ROTATE_MS, ft.AnimationCurve.LINEAR),
            animate_offset=ft.Animation(120, ft.AnimationCurve.EASE_OUT),
        )
        overlay = ft.Container(
            left=0, right=0, top=0, bottom=0,
            alignment=ft.Alignment(POS_X[rel], POS_Y[rel]),
            animate=ft.Animation(ROTATE_MS, ft.AnimationCurve.EASE_IN_OUT),
            content=box,
        )
        return {"idx": idx, "kind": kind, "img": img, "box": box, "overlay": overlay}

    for rel in (-1, 0, 1):
        i = game.idx + rel
        if 0 <= i < game.total:
            track[i] = make_slot(i, rel)

    def layer_controls():
        return [s["overlay"] for s in track.values()]

    layer = ft.Stack(layer_controls(), left=0, right=0, top=0, bottom=0)

    def place(slot: dict, rel: int):
        """Moves a monster to its slot relative to the current target (animated)."""
        rel = max(-2, min(2, rel))
        slot["overlay"].alignment = ft.Alignment(POS_X[rel], POS_Y[rel])
        slot["box"].animate_scale = ft.Animation(ROTATE_MS, ft.AnimationCurve.EASE_IN_OUT)
        slot["box"].scale = SCALE[rel]
        slot["box"].opacity = OPACITY[rel]
        slot["overlay"].update()

    async def rotate():
        """Row rotation after game.idx changed: right after a hit, left after a step back."""
        lo, hi = game.idx - 1, game.idx + 1
        added = False
        for i, start in ((lo, -2), (hi, 2)):
            if 0 <= i < game.total and i not in track:
                track[i] = make_slot(i, start)
                added = True
        if added:
            layer.controls = layer_controls()
            layer.update()
            await asyncio.sleep(0.05)
        for i, slot in list(track.items()):
            place(slot, i - game.idx)
        await asyncio.sleep(ROTATE_MS / 1000 + 0.1)
        for i in [k for k in track if abs(k - game.idx) > 1]:
            del track[i]
        layer.controls = layer_controls()
        layer.update()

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
    red_flash = ft.Container(
        left=0, right=0, top=0, bottom=0, bgcolor="#B3121B", opacity=0,
        animate_opacity=ft.Animation(120, ft.AnimationCurve.LINEAR),
    )

    # ---- time bar across the top of the scene ----
    t_fill = ft.Container(expand=1000, height=4, bgcolor=BRIGHT)
    t_rest = ft.Container(expand=1, height=4)
    timer_bar = ft.Row([t_fill, t_rest], spacing=0, left=0, right=0, top=0, height=4)

    # ---- message banner ----
    banner_txt = mono("", 11, "#FFFFFF", text_align=ft.TextAlign.CENTER)
    banner = ft.Container(
        visible=False,
        padding=ft.Padding.symmetric(vertical=5, horizontal=12),
        border_radius=ft.BorderRadius.all(4),
        content=banner_txt,
    )
    banner_overlay = ft.Container(left=0, right=0, top=10, alignment=ft.Alignment.CENTER, content=banner)
    BANNER = {
        "good": ("#0F3D2E", "#2DB84D", "#7CFFB2"),
        "warn": ("#3A2A06", "#FFC627", "#FFE08A"),
        "bad": ("#3D0A0A", "#B3121B", "#FF8A80"),
    }

    def show_banner(text: str, kind: str = "warn"):
        bg, border, fg = BANNER[kind]
        banner.bgcolor = bg
        banner.border = ft.Border.all(2, border)
        banner_txt.value = text
        banner_txt.color = fg
        banner.visible = True
        banner.update()

    def hide_banner():
        banner.visible = False
        banner.update()

    # ---- level prompt (between Level 1 and Level 2) ----
    def make_click(name):
        async def handler(e):
            press(name)
        return handler

    prompt_title = mono("", 15, BRIGHT, text_align=ft.TextAlign.CENTER)
    prompt_sub = mono("", 11, "#FFFFFF", text_align=ft.TextAlign.CENTER)

    def prompt_button(text, name, bg, fg):
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=8, horizontal=12),
            bgcolor=bg,
            border=ft.Border.all(2, "#7A5200"),
            on_click=make_click(name),
            content=mono(text, 11, fg),
        )

    prompt_box = ft.Container(
        visible=False,
        padding=14,
        bgcolor="#1A0A0C",
        border=ft.Border.all(3, BRIGHT),
        border_radius=ft.BorderRadius.all(6),
        content=ft.Column(
            [
                prompt_title,
                prompt_sub,
                ft.Row(
                    [
                        prompt_button("UP: SHIFT TO LEVEL 2", "up", BRIGHT, "#1A0A0C"),
                        prompt_button("RIGHT: FINISH HERE", "right", "#2A0A10", "#FFFFFF"),
                    ],
                    spacing=10,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
            ],
            tight=True,
            spacing=8,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    prompt_overlay = fill_overlay(prompt_box, ft.Alignment(0, -0.35))

    def show_prompt():
        prompt_title.value = f"LEVEL {game.level_no - 1} COMPLETE!"
        prompt_sub.value = f"SHIFT TO LEVEL {game.level_no}? TARGETS {TIERS[game.tier_name][0]} - {TIERS[game.tier_name][-1]} cmH2O"
        prompt_box.visible = True
        prompt_box.update()

    def hide_prompt():
        prompt_box.visible = False
        prompt_box.update()

    # ---- top-right: level + score, and exit ----
    info_txt = mono("", 9, GOLD)
    info_box = ft.Container(right=6, top=10, content=info_txt)
    exit_btn = ft.Container(
        left=6,
        top=10,
        padding=ft.Padding.symmetric(vertical=5, horizontal=10),
        bgcolor=ft.Colors.with_opacity(0.75, "#1A0A0C"),
        border=ft.Border.all(2, "#B3121B"),
        on_click=leave,
        content=ft.Row([ft.Icon(ft.Icons.CLOSE, color="#FF5E5E", size=14), mono("EXIT TRAINING", 10)], spacing=5),
    )

    # ---- on-screen D-pad (same inputs as the keyboard arrows) ----
    def key(icon, name=None):
        return ft.Container(
            width=30,
            height=30,
            bgcolor=ft.Colors.with_opacity(0.75, DIM),
            border=ft.Border.all(1, EDGE),
            border_radius=ft.BorderRadius.all(4),
            alignment=ft.Alignment.CENTER,
            on_click=make_click(name) if name else None,
            content=ft.Icon(icon, size=16, color="#FFFFFF") if icon else None,
        )

    dpad = ft.Container(
        right=6,
        bottom=6,
        content=ft.Column(
            [
                mono("UP fire", 8, BRIGHT),
                mono("RIGHT can't", 8, "#FF8A80"),
                mono("LEFT relax", 8, "#7CFFB2"),
                ft.Row([ft.Container(width=30, height=30), key(ft.Icons.KEYBOARD_ARROW_UP, "up"), ft.Container(width=30, height=30)], spacing=2),
                ft.Row([key(ft.Icons.KEYBOARD_ARROW_LEFT, "left"), key(None), key(ft.Icons.KEYBOARD_ARROW_RIGHT, "right")], spacing=2),
            ],
            spacing=2,
            horizontal_alignment=ft.CrossAxisAlignment.END,
        ),
    )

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
                red_flash,
                timer_bar,
                banner_overlay,
                prompt_overlay,
                info_box,
                dpad,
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
    target_line = ft.Container(
        left=0, right=0, bottom=GAUGE_INNER * game.target / scale_max(), height=3, bgcolor=BRIGHT,
        animate_position=ft.Animation(300, ft.AnimationCurve.EASE_OUT),
    )
    gauge = ft.Container(
        width=38,
        height=GAUGE_H,
        border=ft.Border.all(2, GOLD),
        border_radius=ft.BorderRadius.all(8),
        bgcolor="#2A0A10",
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Stack([fill, target_line], width=34, height=GAUGE_INNER),
    )
    target_txt = mono(f"Target {game.target} cmH2O", 10, BRIGHT, text_align=ft.TextAlign.CENTER)
    time_txt = mono(f"Time {game.time_left:.1f}s", 9, GOLD, text_align=ft.TextAlign.CENTER)
    level_txt = mono("", 13)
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
                target_txt,
                time_txt,
                ft.Container(height=2, bgcolor=EDGE),
                ft.Row([level_txt], alignment=ft.MainAxisAlignment.CENTER),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=PANEL_SPACING,
            scroll=ft.ScrollMode.AUTO,   # safety net only; the layout budget keeps it visible
        ),
    )

    # ================= bottom bar: health + ammo =================
    hearts = [ft.Icon(ft.Icons.FAVORITE, color=BLOOD, size=12) for _ in range(5)]
    health_txt = mono("100%", 14)
    health_panel = ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
        bgcolor=PANEL,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.FAVORITE, color=BLOOD, size=26),
                ft.Column([mono("Health", 10, GOLD), health_txt], spacing=0),
                ft.Row(hearts, spacing=2),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )

    def bullet():
        return ft.Container(
            width=6,
            height=18,
            bgcolor="#3A3320",
            border_radius=ft.BorderRadius(top_left=3, top_right=3, bottom_left=0, bottom_right=0),
        )

    bullets = [bullet() for _ in range(AMMO_SLOTS)]
    ammo_txt = mono("", 14)
    ammo_panel = ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=4, horizontal=10),
        bgcolor=PANEL,
        border=ft.Border.all(2, EDGE),
        border_radius=ft.BorderRadius.all(6),
        content=ft.Row(
            [bullet(), ft.Column([mono("Ammo", 10, GOLD), ammo_txt], spacing=0), ft.Row(bullets, spacing=4)],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    bottom_bar = ft.Row([health_panel, ammo_panel], spacing=GAP, height=BAR_H)

    # ================= HUD updates =================
    def paint_hud():
        """Sets every HUD control from the game state (no update calls)."""
        for i, b in enumerate(bullets):
            if i < game.ammo:
                if game.bonus:
                    b.bgcolor = "#3DDC84"          # relax bonus try
                elif game.mode == "final":
                    b.bgcolor = "#FF5E3A"          # the one last try
                else:
                    b.bgcolor = "#E0B04A"
            else:
                b.bgcolor = "#3A3320"
        ammo_txt.value = f"{game.ammo}/{AMMO_SLOTS}"
        on = (game.health + 19) // 20
        for i, h in enumerate(hearts):
            h.icon = ft.Icons.FAVORITE if i < on else ft.Icons.FAVORITE_BORDER
        health_txt.value = f"{game.health}%"
        tag = {"check": "CHECK  ", "final": "LAST TRY  "}.get(game.mode, "")
        info_txt.value = f"{tag}LEVEL {game.level_no}   SCORE {game.score}"
        target_txt.value = f"Target {game.target} cmH2O"
        target_line.bottom = GAUGE_INNER * game.target / scale_max()
        level_txt.value = f"Lv{game.level_no}: {game.level_pos}/{game.level_size}"

    def refresh_hud():
        paint_hud()
        push()
        for c in (ammo_panel, health_panel, info_box, target_txt, target_line, level_txt):
            c.update()

    def draw_pressure(value: float):
        st["pressure"] = value
        push()
        fill.height = GAUGE_INNER * min(value / scale_max(), 1.0)
        num.value = f"{value:.0f}"
        gauge_col.update()

    def draw_timer():
        if game.phase == "aim":
            frac = game.time_left / game.attempt_seconds
            time_txt.value = f"Time {game.time_left:.1f}s"
            urgent = game.time_left < 3
        else:
            frac, urgent = 0.0, False
            time_txt.value = "Time --"
        a = int(frac * 1000)
        t_fill.visible = a > 0
        t_fill.expand = max(a, 1)
        t_rest.expand = max(1000 - a, 1)
        t_fill.bgcolor = "#FF5E5E" if urgent else BRIGHT
        timer_bar.update()
        time_txt.update()

    def push():
        """Latest training state for a clinic that was given live access (never raises)."""
        live_svc.publish(user.id, {
            "train_mode": mode, "label": label, "start_tier": game.start_tier,
            "phase": game.phase, "rule": game.mode, "idx": game.idx, "total": game.total,
            "ladder": list(game.ladder), "hit": sorted(game.hit_set), "target": game.target,
            "level": game.level_no, "pos": game.level_pos, "size": game.level_size,
            "time_left": round(game.time_left, 1), "attempt_seconds": game.attempt_seconds,
            "ammo": game.ammo, "bonus": game.bonus, "health": game.health, "score": game.score,
            "pressure": st.get("pressure", 0), "scale": round(scale_max(), 1),
            "hits": game.hits, "steps_back": game.steps_back,
        })

    paint_hud()
    push()

    # ================= effects (all act on the monster in front of the gun) =================
    def approach_start(slot=None):
        """The monster in front creeps closer for as long as the clock runs."""
        slot = slot or track.get(game.idx)
        if not slot:
            return
        slot["box"].animate_scale = ft.Animation(int(game.attempt_seconds * 1000), ft.AnimationCurve.LINEAR)
        slot["box"].scale = 1.12
        slot["box"].update()

    def approach_reset(slot=None):
        slot = slot or track.get(game.idx)
        if not slot:
            return
        slot["box"].animate_scale = ft.Animation(150, ft.AnimationCurve.EASE_OUT)
        slot["box"].scale = 1.0
        slot["box"].update()

    async def gauge_to(value: float):
        draw_pressure(value)
        await asyncio.sleep(0.45)
        draw_pressure(0)

    async def struggle_to(target: float):
        """A miss from RIGHT / the D-pad / the timer: the needle rises slowly, strains just under the
        target line and gives out. A different peak every time, like a patient trying in vain."""
        if st.get("live_core"):
            await asyncio.sleep(0.45)            # a real core is streaming: the gauge already shows the real breath
            return
        peak = failed_peak(target, last=st.get("last_miss"))
        st["last_miss"] = peak
        for value, wait in struggle_curve(target, peak):
            if not alive["v"]:
                return
            draw_pressure(value)
            await asyncio.sleep(wait)

    async def fire_fx(c, reached: int):
        await gauge_to(reached)
        flash_box.opacity, flash_box.scale = 1, 1.0
        gun_box.offset = ft.Offset(0, 0.10)
        flash_box.update()
        gun_box.update()
        await asyncio.sleep(0.07)
        flash_box.opacity, flash_box.scale = 0, 0.6
        gun_box.offset = ft.Offset(0, 0)
        flash_box.update()
        gun_box.update()
        if c:
            c["img"].src = mons.src(c["kind"], flash=True)
            c["img"].update()
            for dx in (0.07, -0.07, 0.04, 0.0):
                c["box"].offset = ft.Offset(dx, 0.0)
                c["box"].update()
                await asyncio.sleep(0.05)
            c["img"].src = mons.src(c["kind"])
            c["img"].update()

    async def miss_fx(c, reached: int):
        await struggle_to(reached)
        if c:
            c["box"].animate_scale = ft.Animation(120, ft.AnimationCurve.EASE_OUT)
            c["box"].scale = 1.3
            c["box"].update()
        red_flash.opacity = 0.35
        red_flash.update()
        await asyncio.sleep(0.18)
        if c:
            c["box"].scale = 1.0
            c["box"].update()
        red_flash.opacity = 0
        red_flash.update()
        await asyncio.sleep(0.15)

    async def die_fx(c):
        """The last monster of the ladder falls away (nothing left to rotate to)."""
        if not c:
            return
        c["box"].animate_offset = ft.Animation(450, ft.AnimationCurve.EASE_IN)
        c["box"].opacity = 0
        c["box"].offset = ft.Offset(0, 0.35)
        c["box"].scale = 0.85
        c["box"].update()
        await asyncio.sleep(0.5)

    async def eaten_fx(c, reached: int):
        await struggle_to(reached)
        if c:
            c["box"].animate_scale = ft.Animation(350, ft.AnimationCurve.EASE_IN)
            c["box"].scale = 3.2
            c["box"].update()
        red_flash.opacity = 0.6
        red_flash.update()
        show_banner("YOU WERE EATEN", "bad")
        await asyncio.sleep(1.7)

    def stop_input():
        alive["v"] = False
        page.on_keyboard_event = None
        live_svc.clear(user.id)

    async def finish():
        """Save the run, then show the results (estimated max + high scores)."""
        stop_input()
        summary = game.summary()
        result = save_run(user.id, mode, summary)
        nav.game_results(mode, summary, result)

    async def apply_event(ev: str, idx_before: int):
        """idx_before = the target that was in front of the gun when the input happened."""
        reached = game.ladder[idx_before]
        c = track.get(idx_before)
        live_svc.add_event(user.id, live_svc.describe(ev, reached, game.target))
        try:
            approach_reset(c)
            if ev in ("hit", "prompt", "recheck"):
                await fire_fx(c, reached)
                refresh_hud()
                if ev == "recheck":
                    show_banner(f"CONSISTENT! ONE LAST TRY AT {game.target}", "warn")
                await rotate()                         # row rotates right
                if ev == "prompt":
                    show_prompt()                      # wait for UP (shift) or RIGHT (finish)
                    return
                if ev == "recheck":
                    await asyncio.sleep(0.5)
                    hide_banner()
                approach_start()
            elif ev == "shifted":
                hide_prompt()
                refresh_hud()
                show_banner(f"LEVEL {game.level_no}!  TARGETS {TIERS[game.tier_name][0]} - {TIERS[game.tier_name][-1]}", "good")
                await asyncio.sleep(1.1)
                hide_banner()
                approach_start()
            elif ev == "finish":
                hide_prompt()
                show_banner("TRAINING COMPLETE", "good")
                await asyncio.sleep(1.3)
                await finish()
                return
            elif ev == "win":
                await fire_fx(c, reached)
                refresh_hud()
                await die_fx(c)
                show_banner("YOU WIN!", "good")
                await asyncio.sleep(1.6)
                await finish()
                return
            elif ev == "retry":
                await miss_fx(c, reached)
                refresh_hud()
                show_banner("TRY AGAIN", "warn")
                await asyncio.sleep(0.7)
                hide_banner()
                approach_start()
            elif ev == "need_relax":
                await miss_fx(c, reached)
                refresh_hud()
                draw_timer()
                show_banner(relax_msg(), "good")
            elif ev == "bonus":
                refresh_hud()
                show_banner("+1 AMMO - FINAL TRY!", "warn")
                await asyncio.sleep(0.9)
                hide_banner()
                approach_start()
            elif ev == "back":
                await miss_fx(c, reached)
                refresh_hud()
                show_banner(f"STEP BACK: HIT {game.target} AGAIN (CONSISTENCY CHECK)", "bad")
                await rotate()                         # row rotates left
                await asyncio.sleep(0.5)
                hide_banner()
                approach_start()
            elif ev == "eaten":
                await eaten_fx(c, reached)
                refresh_hud()
                await finish()
                return
        except Exception:
            pass
        finally:
            if not game.over:
                st["busy"] = False

    # ================= input =================
    def press(name: str):
        if st["busy"] or game.over or not alive["v"]:
            return
        idx_before = game.idx
        if game.phase == "prompt":
            action = {"up": game.shift, "right": game.stop_here}.get(name)
        else:
            action = {"up": game.fire, "right": game.miss, "left": game.relax}.get(name)
        if action is None:
            return
        ev = action()
        if ev == "ignored":
            return
        if ev == "bonus":
            hide_banner()
        st["busy"] = True
        tasks.append(page.run_task(apply_event, ev, idx_before))

    async def on_key(e):
        k = str(getattr(e, "key", "")).lower().replace(" ", "")
        name = KEYMAP.get(k)
        if name:
            press(name)

    page.on_keyboard_event = on_key
    dpad.visible = False        # keys only: arrows or W A D (UP = reached, RIGHT = could not, LEFT = relaxed)

    # ================= the core's own D-pad (firmware 0.2+): works in every input mode =================
    _btn_link = getattr(getattr(nav.state, "link", None), "core", None)
    if _btn_link is not None:
        from exerair.core import protocol as _proto
        _btn_unsub = []

        def on_core_button(msg):
            if not alive["v"]:
                for u in _btn_unsub:
                    u()
                _btn_unsub.clear()
                return
            if isinstance(msg, _proto.Button) and msg.pressed:
                name = CORE_BUTTONS.get(msg.name)
                if name:
                    press(name)

        _btn_unsub.append(_btn_link.subscribe(on_core_button))

    # ================= real core input (EXERAIR_SOURCE=sim|ble): blowing replaces the D-pad =================
    core_link = getattr(nav.state, "link", None)
    core = getattr(core_link, "core", None)
    relax_msg = lambda: "OUT OF TRIES - RELAX, SLOW BREATH, PRESS LEFT"
    import os

    if core is not None and os.environ.get("EXERAIR_INPUT", "blow").strip().lower() != "keys":
        import time

        from exerair.core import protocol as proto
        from exerair.core.blow_input import BlowInput

        direction = "I" if mode == "mip" else "E"
        relax_msg = lambda: "OUT OF TRIES - ONE SLOW, GENTLE BREATH"
        dpad.visible = False

        def prompt_pill(text, color, name):
            return ft.Container(
                padding=ft.Padding.symmetric(vertical=8, horizontal=14),
                bgcolor=ft.Colors.with_opacity(0.85, DIM),
                border=ft.Border.all(2, color),
                border_radius=ft.BorderRadius.all(6),
                on_click=lambda e: press(name),
                content=mono(text, 11, color),
            )

        prompt_btns = ft.Container(
            left=0, right=0, bottom=10, visible=False,
            content=ft.Row(
                [prompt_pill("NEXT LEVEL", BRIGHT, "up"), prompt_pill("FINISH HERE", "#FF8A80", "right")],
                alignment=ft.MainAxisAlignment.CENTER, spacing=14,
            ),
        )
        stack = viewport.content.controls
        stack.insert(len(stack) - 1, prompt_btns)      # above the monsters, below the EXIT button

        def show_prompt_buttons(on):
            prompt_btns.visible = on
            try:
                prompt_btns.update()
            except Exception:
                pass

        def safe_draw(v):
            try:
                draw_pressure(v)
            except Exception:
                pass

        async def core_set_target(value):
            try:
                await core.set_target(direction, value)
            except Exception:
                pass

        async def core_stop():
            try:
                await core.stop()
            except Exception:
                pass

        blow = BlowInput(
            direction, game, press=press, draw=safe_draw, is_busy=lambda: st["busy"],
            set_target=lambda v: tasks.append(page.run_task(core_set_target, v)),
            show_prompt_buttons=show_prompt_buttons,
        )
        token = object()
        core_link.active_game = token
        unsubscribe = []

        def core_release():
            for u in unsubscribe:
                u()
            unsubscribe.clear()
            if getattr(core_link, "active_game", None) is token:
                core_link.active_game = None
                page.run_task(core_stop)

        async def core_lost(reason="DISCONNECTED"):
            show_banner("SENSOR ERROR - CHECK THE CORE" if reason == "SENSOR_FAULT" else "CORE DISCONNECTED", "bad")
            await asyncio.sleep(1.6)
            await leave()

        def on_core_message(msg):
            if not alive["v"]:
                core_release()
                return
            if isinstance(msg, proto.Pressure):
                blow.pressure(msg.value, time.monotonic())
            elif isinstance(msg, proto.Breath):
                blow.breath(msg.direction, msg.peak)
            elif isinstance(msg, proto.Idle) and msg.reason in ("DISCONNECTED", "SENSOR_FAULT"):
                tasks.append(page.run_task(core_lost, msg.reason))

        async def core_start():
            try:
                if not core.connected:
                    raise RuntimeError("core not connected")
                await core.stop()                       # valves open, idle: also clears a previous session
                fresh = await core.ask_status()         # no sensor yet: skip the core silently, keys still work
                if not fresh.sensor_ok:
                    st["busy"] = False
                    return
                await core.tare()                       # zero the sensor with the mouthpiece open
                await core.set_target(direction, game.target)
                await core.train(direction)
                st["live_core"] = True                  # real pressure from here on: no simulated misses
            except Exception as ex:
                show_banner(f"CORE ERROR: {ex}", "bad")
                await asyncio.sleep(2.0)
                await leave()
                return
            if not game.over:
                st["busy"] = False

        st["busy"] = True                               # the clock waits until the core is ready
        unsubscribe.append(core.subscribe(on_core_message))
        tasks.append(page.run_task(core_start))

    async def ticker():
        try:
            await asyncio.sleep(0.4)
            approach_start()
            while alive["v"]:
                await asyncio.sleep(0.1)
                if game.over:
                    return
                paused = st["busy"]
                idx_before = game.idx
                ev = game.tick(0.1, paused=paused)
                if not paused:
                    draw_timer()
                    st["n"] = st.get("n", 0) + 1
                    if st["n"] % 5 == 0:
                        push()
                if ev:
                    st["busy"] = True
                    tasks.append(page.run_task(apply_event, ev, idx_before))
        except Exception:
            return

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

    tasks.append(page.run_task(ticker))
    tasks.append(page.run_task(flicker))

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
