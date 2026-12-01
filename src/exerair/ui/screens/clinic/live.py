import asyncio
import time

import flet as ft

from exerair.services import clinic, live
from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.screens.clinic.look import BAD, GOOD, WARN, Look, alive

RULE = {"normal": "Normal tries", "check": "Consistency check", "final": "One last try"}
PHASE = {
    "aim": "Breathing",
    "relax": "Relaxing (bonus try next)",
    "prompt": "Level done, choosing",
    "eaten": "Run over",
    "won": "Finished",
}


def clinic_live_view(nav, patient):
    L = Look(nav)
    p = L.p
    user = nav.state.user
    back = lambda e: nav.clinic_home()
    if not clinic.can_live(user.id, patient["id"]):
        return L.page([
            L.header(patient["name"], "Live training", back=back),
            L.card(L.muted("This patient has not approved live access (or took it back).", 14)),
        ])

    badge = ft.Container()
    target = ft.Text("--", size=L.sz(72), weight=ft.FontWeight.W_800, color=p.mip_color)
    target_sub = L.muted("", 13)
    pressure_holder = ft.Container(content=L.bar(0, p.mip_color, 16))
    pressure_txt = L.text("0 cmH\u2082O", 14, bold=True)
    time_holder = ft.Container(content=L.bar(0, p.mep_color, 10))
    time_txt = L.muted("", 12)
    ladder = ft.Row([], spacing=6, run_spacing=6, wrap=True)
    facts = {k: L.text("--", 16, bold=True) for k in ("rule", "phase", "ammo", "health", "score", "mode")}
    feed = ft.Column([], spacing=6)
    events = []

    def set_badge(label, color):
        badge.content = L.chip(label, color)

    def fact(label, key):
        return ft.Column([L.muted(label, 11), facts[key]], spacing=2, expand=True)

    def apply(data):
        st = data["state"]
        if st:
            set_badge("LIVE", GOOD)
            target.value = str(st["target"])
            target_sub.value = f"cmH\u2082O  \u2022  Level {st['level']}, target {st['pos']} of {st['size']}"
            pressure_holder.content = L.bar(st["pressure"] / max(st["scale"], 1), p.mip_color, 16)
            pressure_txt.value = f"{st['pressure']:g} cmH\u2082O"
            time_holder.content = L.bar(st["time_left"] / max(st["attempt_seconds"], 1), p.mep_color if st["time_left"] >= 3 else BAD, 10)
            time_txt.value = f"{st['time_left']:.1f}s left to reach it"
            chips = []
            for i, tv in enumerate(st["ladder"]):
                hit = i in st["hit"]
                now = i == st["idx"] and st["phase"] != "won"
                chips.append(L.chip(f"{tv}" + (" \u2713" if hit and not now else ""), p.mip_color if now else (GOOD if hit else p.muted)))
            ladder.controls = chips
            facts["rule"].value = RULE.get(st["rule"], st["rule"])
            facts["phase"].value = PHASE.get(st["phase"], st["phase"])
            facts["ammo"].value = ("\u25cf" * st["ammo"] + "\u25cb" * max(0, 3 - st["ammo"])) + (" bonus" if st["bonus"] else "")
            facts["health"].value = f"{st['health']}%"
            facts["score"].value = str(st["score"])
            facts["mode"].value = f"{st['label']}  \u2022  {st['hits']} hits, {st['steps_back']} step-backs"
        else:
            age = data["age"]
            set_badge("NOT TRAINING" if age is None else f"OFFLINE ({int(age)}s ago)", p.muted)
            time_txt.value = "Waiting for the patient to start training..."
        feed.controls = [
            ft.Row(
                [ft.Container(width=64, content=L.muted(time.strftime("%H:%M:%S", time.localtime(e["ts"])), 11)),
                 ft.Container(expand=True, content=L.text(e["text"], 13))],
                spacing=8,
            )
            for e in events[:12]
        ]

    set_badge("CONNECTING", WARN)
    clinic.log_access(user.id, patient["id"], "Opened live training")

    async def loop(tok):
        last = 0
        first = True
        while alive(nav, tok):
            try:
                data = live.read(user.id, patient["id"], last)
            except PermissionError:
                set_badge("ACCESS TAKEN BACK", BAD)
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
    return L.page([
        L.header(patient["name"], "Live training", back=back),
        L.patient_tabs(patient, "live"),
        ft.Row([L.section("Right now"), badge], spacing=10),
        L.card(ft.Column(
            [L.muted("Target", 12), target, target_sub, ft.Container(height=4),
             L.muted("Breath pressure", 12), pressure_holder, pressure_txt, ft.Container(height=4),
             L.muted("Time", 12), time_holder, time_txt],
            spacing=4,
        )),
        L.card(ft.Column(
            [ft.Row([fact("Rule", "rule"), fact("State", "phase")]),
             ft.Row([fact("Attempts", "ammo"), fact("Health", "health")]),
             ft.Row([fact("Score", "score"), fact("Mode", "mode")])],
            spacing=14,
        )),
        L.card(ft.Column([L.muted("Target ladder", 12), ladder], spacing=8)),
        L.card(ft.Column([L.muted("What just happened", 12), feed], spacing=8)),
    ])
