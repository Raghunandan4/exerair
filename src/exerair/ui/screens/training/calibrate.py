"""Before the game: start from the last known maximum, or measure a fresh one with the core."""
import asyncio
import random

import flet as ft

from exerair.core import protocol as proto
from exerair.core.game import failed_peak, struggle_curve
from exerair.core.start import start_for
from exerair.services.calibration import previous_max, save_calibration
from exerair.ui.components.baseline_gauge import BaselineGauge

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
MUTED = "#C9A0A0"
MODE_INFO = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
SOURCE_TEXT = {"calibration": "calibration", "game": "last game"}
MIN_REAL_BREATH = 3.0          # below this the core saw no real breath
SIM_MAX_BAND = (60, 70)        # simulation (no sensor yet): UP gives a maximum in this band, cmH2O


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def calibrate_view(nav, mode: str) -> ft.Control:
    page = nav.page
    user = nav.state.user
    label, short, accent = MODE_INFO[mode]
    direction = "I" if mode == "mip" else "E"
    action = "BREATHE IN" if mode == "mip" else "BLOW OUT"
    link = getattr(nav.state, "link", None)
    core = getattr(link, "core", None)
    prev = previous_max(user.id, mode)
    alive = {"v": True}
    run = {"task": None, "shown": 0.0}

    # ---------- shared pieces ----------
    def button(text, on_click, color=AMBER, sub=""):
        lines = [mono(text, 14, color, text_align=ft.TextAlign.CENTER)]
        if sub:
            lines.append(mono(sub, 10, MUTED, weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER))
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=12, horizontal=14),
            bgcolor="#1A0A0C",
            border=ft.Border.all(2, color),
            border_radius=ft.BorderRadius.all(4),
            on_click=on_click,
            content=ft.Column(lines, spacing=2, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
        )

    stage = ft.Container(expand=True)

    def show(content):
        stage.content = content
        try:
            stage.update()
        except Exception:
            pass

    def apply(value):
        """Remember where this person should start, then on to the game menu."""
        tier, target = start_for(value)
        nav.state.tier = tier
        targets = dict(getattr(nav.state, "start_targets", None) or {})
        targets[mode] = target
        nav.state.start_targets = targets
        alive["v"] = False
        nav.game_menu(mode)

    def skip(e=None):
        targets = dict(getattr(nav.state, "start_targets", None) or {})
        targets.pop(mode, None)
        nav.state.start_targets = targets
        alive["v"] = False
        nav.game_menu(mode)

    def leave(e=None):
        alive["v"] = False
        if run["task"] is not None:
            run["task"].cancel()
        if core is not None:
            page.run_task(release_core)
        nav.home()

    async def release_core():
        try:
            await core.stop()
        except Exception:
            pass

    # ---------- the choice ----------
    def choice():
        items = [mono("BEFORE YOU START", 12, MUTED), mono(f"{label} WARM-UP", 22, AMBER)]
        if prev:
            tier, target = start_for(prev["value"])
            when = str(prev["at"])[:10]
            items.append(mono(f"Last maximum: {prev['value']:.0f} cmH2O", 16))
            items.append(mono(f"{when}  .  from {SOURCE_TEXT.get(prev['source'], prev['source'])}", 10, MUTED))
            items.append(ft.Container(height=6))
            items.append(button("START FROM LAST VALUE", lambda e: apply(prev["value"]),
                                sub=f"first target {target} cmH2O"))
        else:
            items.append(mono("No earlier value yet.", 14, MUTED))
        if True:                                # no core or no sensor: the keys do the measuring
            items.append(button("RECALIBRATE NOW", lambda e: start_calibration(), accent,
                                sub="the core measures your strongest breath"))
        items.append(button("SKIP, USE THE LEVEL TIER", skip, MUTED))
        return ft.Column(items, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                         alignment=ft.MainAxisAlignment.CENTER, expand=True)

    # ---------- the measurement ----------
    target_txt = mono("GET READY", 24, AMBER, text_align=ft.TextAlign.CENTER)
    gauge = BaselineGauge(width=320, color=accent, muted=MUTED, font_family=MONO)
    status_txt = mono("Sit upright, mouthpiece sealed.", 12, MUTED, weight=ft.FontWeight.W_600,
                      text_align=ft.TextAlign.CENTER)
    steps = [ft.Container(width=22, height=10, bgcolor="#3A1014", border_radius=ft.BorderRadius.all(2))
             for _ in proto.TARGETS]
    steps_row = ft.Row(steps, spacing=4, alignment=ft.MainAxisAlignment.CENTER)
    gauge_card = ft.Container(
        content=gauge.control, alignment=ft.Alignment.CENTER,
        padding=ft.Padding.symmetric(vertical=14, horizontal=8),
        bgcolor=ft.Colors.with_opacity(0.06, "#FFFFFF"), border_radius=ft.BorderRadius.all(16),
    )

    def running_view():
        return ft.Column(
            [
                mono(f"{label} MAXIMUM", 12, MUTED),
                target_txt,
                gauge_card,
                steps_row,
                status_txt,
                ft.Container(height=8),
                button("CANCEL", cancel_calibration, MUTED),
            ],
            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            alignment=ft.MainAxisAlignment.CENTER, expand=True,
        )

    def set_text(ctl, value):
        ctl.value = value
        try:
            ctl.update()
        except Exception:
            pass

    def on_core_message(msg):
        if not alive["v"]:
            return
        if isinstance(msg, proto.Pressure):
            v = max(msg.value if direction == "E" else -msg.value, 0.0)
            if abs(v - run["shown"]) >= 1.0 or (v == 0.0 and run["shown"] != 0.0):
                run["shown"] = v
                gauge.show(v)
        elif isinstance(msg, proto.CalTest) and msg.direction == direction:
            set_text(target_txt, f"{action} TO {msg.target:.0f}")
            set_text(status_txt, "As hard and as fast as you can.")
            i = proto.TARGETS.index(int(msg.target))
            steps[i].bgcolor = AMBER
            steps[i].update()
        elif isinstance(msg, proto.CalPass) and msg.direction == direction:
            set_text(status_txt, f"Reached {msg.peak:.0f}. Next one is higher.")
            i = proto.TARGETS.index(int(msg.target))
            steps[i].bgcolor = accent
            steps[i].update()
        elif isinstance(msg, proto.CalMiss) and msg.direction == direction:
            set_text(status_txt, f"Reached {msg.peak:.0f}. Try again ({msg.tries}/{msg.max_tries}).")

    def problem(text):
        show(ft.Column(
            [mono("COULDN'T FINISH", 20, AMBER, text_align=ft.TextAlign.CENTER),
             mono(text, 12, MUTED, weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER),
             button("TRY AGAIN", lambda e: start_calibration(), accent),
             button("BACK", lambda e: show(choice()), MUTED)],
            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            alignment=ft.MainAxisAlignment.CENTER, expand=True,
        ))

    def done(value, start_target):
        show(ft.Column(
            [mono("YOUR MAXIMUM", 12, MUTED, text_align=ft.TextAlign.CENTER),
             mono(f"{value:.0f} cmH2O", 36, AMBER, text_align=ft.TextAlign.CENTER),
             mono(f"Saved. The game starts at {start_for(value)[1]} cmH2O.", 12, MUTED,
                  weight=ft.FontWeight.W_600, text_align=ft.TextAlign.CENTER),
             button("CONTINUE", lambda e: apply(value), AMBER)],
            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            alignment=ft.MainAxisAlignment.CENTER, expand=True,
        ))

    keyq = asyncio.Queue()

    def on_key(e):
        k = str(getattr(e, "key", "")).strip().lower()
        if k in ("arrow up", "w"):
            keyq.put_nowait("up")
        elif k in ("arrow right", "d"):
            keyq.put_nowait("right")
        elif k in ("arrow left", "a"):
            keyq.put_nowait("left")

    async def sensor_ready():
        if core is None or not core.connected:
            return False
        try:
            return bool((await core.ask_status()).sensor_ok)
        except Exception:
            return False

    def paint_step(i, color):
        steps[i].bgcolor = color
        try:
            steps[i].update()
        except Exception:
            pass

    async def struggle(target, floor):
        """RIGHT: a weak try. The gauge jolts up, jumps around and stops short of `target`.
        Never the same twice."""
        peak = failed_peak(target, floor=floor, last=run.get("last_miss"))
        run["last_miss"] = peak
        for value, wait in struggle_curve(target, peak, fade=False):
            if not alive["v"]:
                return peak
            gauge.show(value)
            await asyncio.sleep(wait)
        return peak

    def on_core_button(msg):
        """The core's own D-pad does the same as the arrow keys."""
        if alive["v"] and isinstance(msg, getattr(proto, "Button", ())) and msg.pressed:
            name = {"UP": "up", "RIGHT": "right", "LEFT": "left"}.get(msg.name)
            if name:
                keyq.put_nowait(name)

    async def keyed_flow():
        # keys: arrows or W / D / A, and the core's own D-pad works too
        unsubscribe = core.subscribe(on_core_button) if core is not None else None
        try:
            await _keyed_flow()
        finally:
            if unsubscribe:
                unsubscribe()

    def drain_keys():
        while not keyq.empty():
            keyq.get_nowait()

    async def _keyed_flow():
        # Simulation until the sensor feeds this page (like the display's Baseline screen):
        #   UP    = a full-effort breath: the gauge eases up to a random 60-70 cmH2O, saved as the maximum
        #   RIGHT = a weak try that falls short of that: the reading jumps around and stops short, try again
        #   LEFT  = skip and use the level tier
        drain_keys()
        steps_row.visible = False
        try:
            steps_row.update()
        except Exception:
            pass
        set_text(target_txt, f"{action} HARD")
        set_text(status_txt, "As hard and as fast as you can.")
        while True:
            k = await keyq.get()
            if not alive["v"]:
                return
            if k == "up":
                value = float(random.randint(*SIM_MAX_BAND))
                await gauge.ease_to(value)
                if not alive["v"]:
                    return
                set_text(status_txt, f"Maximum {value:.0f} cmH2O.")
                await asyncio.sleep(1.2)
                if not alive["v"]:
                    return
                start_target = float(start_for(value)[1])
                save_calibration(user.id, mode, value, start_target)
                done(value, start_target)
                return
            if k == "right":
                peak = await struggle(SIM_MAX_BAND[0], 0.0)
                if not alive["v"]:
                    return
                set_text(status_txt, f"Reached {peak:.0f}. Take a breath and try again.")
                drain_keys()
                continue
            skip()
            return

    async def calibrate_flow():
        unsubscribe = None
        try:
            for s in steps:
                s.bgcolor = "#3A1014"
            set_text(target_txt, "GET READY")
            gauge.show(0)
            steps_row.visible = True
            run["shown"] = 0.0
            if not await sensor_ready():
                await keyed_flow()
                return
            await core.stop()
            await core.tare()
            unsubscribe = core.subscribe(on_core_message)
            result = await core.calibrate(direction)
            if not alive["v"]:
                return
            value = float(result.max_peaks.get(direction, 0.0))
            start_target = float(result.start_targets.get(direction, 0.0))
            if value < MIN_REAL_BREATH:
                problem("No breath was detected. Check the mouthpiece seal and try again.")
                return
            save_calibration(user.id, mode, value, start_target)
            done(value, start_target)
        except asyncio.CancelledError:
            raise
        except Exception as ex:
            if alive["v"]:
                problem(str(ex))
        finally:
            if unsubscribe:
                unsubscribe()

    def start_calibration():
        show(running_view())
        run["task"] = page.run_task(calibrate_flow)

    def cancel_calibration(e=None):
        if run["task"] is not None:
            run["task"].cancel()
        page.run_task(release_core)
        show(choice())

    page.on_keyboard_event = on_key

    # ---------- layout ----------
    stage.content = choice()
    top = ft.Row(
        [ft.IconButton(icon=ft.Icons.CLOSE, icon_color="#FFFFFF", on_click=leave),
         mono(f"{short} TRAINING", 14, accent)],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    body = ft.Column([top, stage], expand=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=8, horizontal=18),
        content=ft.SafeArea(content=body, expand=True),
    )
