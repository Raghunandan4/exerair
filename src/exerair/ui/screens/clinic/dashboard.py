import asyncio

import flet as ft

from exerair.services import clinic, live
from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.screens.clinic.widgets import (
    DIMC, GOLD, GREEN, RED, TEXT, alive, button, card, chip, shell, t,
)

STATUS = {
    "approved": ("approved", GREEN),
    "pending": ("waiting for patient", GOLD),
    "denied": ("denied", RED),
    "revoked": ("revoked", RED),
}


def patient_card(nav, p):
    scopes = p["scopes"]
    live_ok = scopes.get("live") == "approved"
    any_ok = any(v == "approved" for v in scopes.values())
    chips = []
    for s in clinic.SCOPES:
        if s in scopes:
            label, color = STATUS[scopes[s]]
            chips.append(chip(f"{clinic.LABELS[s]}: {label}", color))
    if live_ok and live.is_live(p["id"]):
        chips.insert(0, chip("TRAINING NOW", GREEN))
    return card(
        ft.Row(
            [
                ft.Column(
                    [t(p["name"], 16, TEXT, True), t(p["email"], 12, DIMC), ft.Row(chips, spacing=6, wrap=True)],
                    spacing=6, expand=True,
                ),
                button("Live training", lambda e, p=p: nav.clinic_live(p), primary=True, enabled=live_ok),
                button("Consultation", lambda e, p=p: nav.clinic_consult(p), enabled=any_ok),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=10, wrap=True,
        )
    )


def clinic_home_view(nav, note=""):
    user = nav.state.user
    clinic_name = (clinic.get_clinician(user.id) or {}).get("clinic_name", "Clinic")
    email = ft.TextField(label="Patient email", width=320)
    status = t(note, 12, GOLD)
    rows = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)

    def fill():
        cards = [patient_card(nav, p) for p in clinic.patients_of(user.id)]
        if not cards:
            cards = [t("No patients yet. Enter a patient's email above to request live access.", 13, DIMC)]
        rows.controls = cards

    def ask(e):
        try:
            r = clinic.request_access(user.id, email.value, "live")
            who = r["patient"]["name"]
            if r["status"] == "approved":
                status.value = f"{who} already approved live access."
            elif r["created"]:
                status.value = f"Request sent to {who}. They will see it in their ExerAir app."
            else:
                status.value = f"Still waiting for {who} to answer."
            email.value = ""
        except Exception as ex:
            status.value = str(ex)
        fill()
        nav.page.update()

    header = ft.Row(
        [
            ft.Column([t(clinic_name, 22, GOLD, True), t(getattr(user, "email", ""), 12, DIMC)], spacing=2),
            ft.Container(expand=True),
            button("Sign out", nav.logout),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    add_row = card(
        ft.Column(
            [
                t("Add a patient", 15, TEXT, True),
                t("The patient gets a request in their app and decides. You start with live training access.", 12, DIMC),
                ft.Row([email, button("Request live access", ask, primary=True)], spacing=10, wrap=True),
                status,
            ],
            spacing=8,
        )
    )
    fill()

    async def refresh(tok):
        while alive(nav, tok):
            await asyncio.sleep(2)
            if not alive(nav, tok):
                return
            try:
                fill()
                rows.update()
            except Exception:
                return

    get_hooks(nav).starter = refresh
    return shell(ft.Column([header, add_row, t("Your patients", 15, TEXT, True), rows], spacing=14, expand=True))
