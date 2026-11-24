import asyncio

import flet as ft

from exerair.services import clinic, live
from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.components.avatar import avatar
from exerair.ui.screens.clinic.look import BAD, GOOD, WARN, Look, alive, avatar_color

STATUS = {
    "approved": ("approved", GOOD),
    "pending": ("waiting for patient", WARN),
    "denied": ("denied", BAD),
    "revoked": ("revoked", BAD),
}


def patient_card(nav, L, p):
    scopes = p["scopes"]
    live_ok = scopes.get("live") == "approved"
    any_ok = any(v == "approved" for v in scopes.values())
    chips = []
    if live_ok and live.is_live(p["id"]):
        chips.append(L.chip("TRAINING NOW", GOOD))
    for s in clinic.SCOPES:
        if s in scopes:
            label, color = STATUS[scopes[s]]
            chips.append(L.chip(f"{clinic.LABELS[s]}: {label}", color))
    return L.card(
        ft.Column(
            [
                ft.Row(
                    [
                        avatar(p["name"], avatar_color(p["id"]), 44),
                        ft.Column([L.text(p["name"], 17, bold=True), L.muted(p["email"])], spacing=2, expand=True),
                    ],
                    spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                ft.Row(chips, spacing=6, run_spacing=6, wrap=True),
                ft.Row(
                    [
                        L.button("Live training", lambda e, p=p: nav.clinic_live(p), primary=True, enabled=live_ok, expand=True),
                        L.button("Consultation", lambda e, p=p: nav.clinic_consult(p), enabled=any_ok, expand=True),
                    ],
                    spacing=10,
                ),
            ],
            spacing=12,
        )
    )


def clinic_home_view(nav, note=""):
    L = Look(nav)
    user = nav.state.user
    clinic_name = (clinic.get_clinician(user.id) or {}).get("clinic_name", "Clinic")
    first = (user.name or "Doctor").split()[0]

    email = ft.TextField(
        label="Patient email", color=L.p.text, border_color=L.p.muted,
        label_style=ft.TextStyle(color=L.p.muted), keyboard_type=ft.KeyboardType.EMAIL,
    )
    status = L.text(note, 13, L.p.mip_color, bold=True)
    rows = ft.Column(spacing=12)

    def fill():
        cards = [patient_card(nav, L, p) for p in clinic.patients_of(user.id)]
        if not cards:
            cards = [L.card(L.muted("No patients yet. Add one above with their ExerAir email.", 13))]
        rows.controls = cards

    def ask(e):
        try:
            r = clinic.request_access(user.id, email.value, "live")
            who = r["patient"]["name"]
            if r["status"] == "approved":
                status.value = f"{who} already approved live access."
            elif r["created"]:
                status.value = f"Request sent to {who}. It shows up on their dashboard."
            else:
                status.value = f"Still waiting for {who} to answer."
            email.value = ""
        except Exception as ex:
            status.value = str(ex)
        fill()
        nav.page.update()

    add_card = L.card(
        ft.Column(
            [
                L.text("Add a patient", 17, bold=True),
                L.muted("They get a request on their dashboard and decide. You start with live training.", 13),
                email,
                L.button("Request live access", ask, primary=True),
                status,
            ],
            spacing=12,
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
    return L.page([L.header(f"Hi, {first}", clinic_name), add_card, L.section("Your patients"), rows])
