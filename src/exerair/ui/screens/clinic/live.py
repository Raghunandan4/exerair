import asyncio
import time

import flet as ft

from exerair.services import clinic, live
from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.screens.clinic.widgets import (
    DIMC, GOLD, GREEN, MAROON, RED, TEXT, alive, bar, button, card, chip, patient_header, shell, t,
)

RULE = {"normal": "Normal tries", "check": "Consistency check", "final": "One last try"}
PHASE = {
    "aim": "Breathing",
    "relax": "Relaxing before the bonus try",
    "prompt": "Level complete - patient choosing",
    "eaten": "Run over (missed)",
    "won": "Finished",
}


def clinic_live_view(nav, p):
    user = nav.state.user
    if not clinic.can_live(user.id, p["id"]):
        return shell(ft.Column([
            button("< Patients", lambda e: nav.clinic_home()),
            t("This patient has not approved live access.", 14, DIMC),
        ], spacing=14))

    badge = ft.Container()
    target = t("--", 64, GOLD, True)
    target_sub = t("", 13, DIMC)
    pressure_holder = ft.Container(content=bar(0, MAROON, 16))
    pressure_txt = t("0 cmH2O", 13, TEXT, True)
    time_holder = ft.Container(content=bar(0, GOLD, 10))
    time_txt = t("--", 12, DIMC)
    ladder = ft.Row([], spacing=6, wrap=True)
    facts = {k: t("--", 18, TEXT, True) for k in ("rule", "phase", "ammo", "health", "score", "mode")}
    feed = ft.Column([], spacing=4, scroll=ft.ScrollMode.AUTO, height=250)
    events = []

    def set_badge(text, color):
        badge.content = chip(text, color)

    def fact(label, key):
        return ft.Column([t(label, 11, DIMC), facts[key]], spacing=2, width=190)

    def apply(data):
        st = data["state"]
        if st:
            set_badge("LIVE", GREEN)
            target.value = str(st["target"])
            target_sub.value = f"cmH2O  -  Level {st['level']}, target {st['pos']} of {st['size']}"
            pressure_holder.content = bar(st["pressure"] / max(st["scale"], 1), MAROON, 16)
            pressure_txt.value = f"{st['pressure']:g} cmH2O"
            time_holder.content = bar(st["time_left"] / max(st["attempt_seconds"], 1), GOLD if st["time_left"] >= 3 else RED, 10)
            time_txt.value = f"{st['time_left']:.1f}s left to reach it"
            chips = []
            for i, tv in enumerate(st["ladder"]):
                hit = i in st["hit"]
                now = i == st["idx"] and st["phase"] != "won"
                color = GOLD if now else (GREEN if hit else DIMC)
                chips.append(chip(f"{tv}" + (" \u2713" if hit and not now else ""), color))
            ladder.controls = chips
            facts["rule"].value = RULE.get(st["rule"], st["rule"])
            facts["phase"].value = PHASE.get(st["phase"], st["phase"])
            facts["ammo"].value = ("\u25cf" * st["ammo"] + "\u25cb" * max(0, 3 - st["ammo"])) + ("  (bonus)" if st["bonus"] else "")
            facts["health"].value = f"{st['health']}%"
            facts["score"].value = str(st["score"])
            facts["mode"].value = f"{st['label']}  -  {st['hits']} hits, {st['steps_back']} step-backs"
        else:
            age = data["age"]
            set_badge("NOT TRAINING" if age is None else f"OFFLINE ({int(age)}s ago)", DIMC)
            time_txt.value = "Waiting for the patient to start training..."
        feed.controls = [
            ft.Row([t(time.strftime("%H:%M:%S", time.localtime(e["ts"])), 11, DIMC), t(e["text"], 13, TEXT)], spacing=10)
            for e in events[:40]
        ]

    set_badge("CONNECTING", GOLD)
    clinic.log_access(user.id, p["id"], "Opened live training")

    async def loop(tok):
        last = 0
        first = True
        while alive(nav, tok):
            try:
                data = live.read(user.id, p["id"], last)
            except PermissionError:
                set_badge("ACCESS REVOKED", RED)
                try:
                    nav.page.update()
                except Exception:
                    pass
                return
            except Exception:
                await asyncio.sleep(1)
                continue
            new = data["events"][-12:] if first else data["events"]
            first = False
            for e in new:
                events.insert(0, e)
            if data["events"]:
                last = data["events"][-1]["id"]
            if not alive(nav, tok):
                return
            apply(data)
            try:
                nav.page.update()
            except Exception:
                return
            await asyncio.sleep(0.5)

    get_hooks(nav).starter = loop
    body = ft.Column(
        [
            patient_header(nav, p, "live"),
            ft.Row([t("Live training", 18, TEXT, True), badge], spacing=12),
            ft.Row(
                [
                    card(
                        ft.Column(
                            [t("Target right now", 12, DIMC), target, target_sub, ft.Container(height=6),
                             t("Breath pressure", 12, DIMC), pressure_holder, pressure_txt,
                             ft.Container(height=6), t("Time", 12, DIMC), time_holder, time_txt],
                            spacing=4,
                        ),
                        expand=3,
                    ),
                    card(
                        ft.Column(
                            [t("Session", 12, DIMC), ft.Row([fact("Rule", "rule"), fact("State", "phase")], wrap=True),
                             ft.Row([fact("Ammo", "ammo"), fact("Health", "health")], wrap=True),
                             ft.Row([fact("Score", "score"), fact("Mode", "mode")], wrap=True)],
                            spacing=14,
                        ),
                        expand=3,
                    ),
                ],
                spacing=14, vertical_alignment=ft.CrossAxisAlignment.START, wrap=True,
            ),
            card(ft.Column([t("Target ladder", 12, DIMC), ladder], spacing=8)),
            card(ft.Column([t("What just happened", 12, DIMC), feed], spacing=8)),
        ],
        spacing=14, scroll=ft.ScrollMode.AUTO, expand=True,
    )
    return shell(body)
