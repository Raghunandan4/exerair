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
    "revoked": ("taken back", BAD),
}


def patient_card(nav, L, uid, p, changed):
    scopes = p["scopes"]
    state = scopes.get("live")
    first = p["name"].split()[0]

    def act(fn, message):
        def handler(e):
            try:
                fn()
                msg = message
            except Exception as ex:
                msg = str(ex)
            changed(msg)
        return handler

    def resend():
        if clinic.resend_request(uid, p["id"], "live") is None:
            clinic.request_access(uid, p["email"], "live")

    chips = []
    if state == "approved" and live.is_live(p["id"]):
        chips.append(L.chip("TRAINING NOW", GOOD))
    for s in clinic.SCOPES:
        if s in scopes:
            label, color = STATUS[scopes[s]]
            chips.append(L.chip(f"{clinic.LABELS[s]}: {label}", color))

    extra = []
    if state == "approved":
        buttons = [
            L.button("Live training", lambda e, p=p: nav.clinic_live(p), primary=True, expand=True),
            L.button("Consultation", lambda e, p=p: nav.clinic_consult(p), expand=True),
        ]
    elif state == "pending":
        extra.append(L.muted(f"Waiting for {first} to accept on their dashboard.", 13))
        buttons = [
            L.button("Cancel request", act(lambda: clinic.cancel_request(uid, p["id"], "live"), f"Request to {first} cancelled."), expand=True),
            L.button("Resend", act(resend, f"Request sent to {first} again."), primary=True, expand=True),
        ]
    else:
        extra.append(L.muted(f"{first} has not given live access.", 13))
        buttons = [
            L.button("Remove", act(lambda: clinic.forget_patient(uid, p["id"]), f"{first} removed from your list."), expand=True),
            L.button("Ask again", act(resend, f"Request sent to {first}."), primary=True, expand=True),
        ]
    return L.card(ft.Column([
        ft.Row([
            avatar(p["name"], avatar_color(p["id"]), 44),
            ft.Column([L.text(p["name"], 17, bold=True), L.muted(p["email"])], spacing=2, expand=True),
        ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ft.Row(chips, spacing=6, run_spacing=6, wrap=True),
        *extra,
        ft.Row(buttons, spacing=10),
    ], spacing=12))


def clinic_home_view(nav, note=""):
    L = Look(nav)
    user = nav.state.user
    clinic_name = (clinic.get_clinician(user.id) or {}).get("clinic_name", "Clinic")
    first = (user.name or "Doctor").split()[0]

    email = ft.TextField(label="Patient email", color=L.p.text, border_color=L.p.muted,
                         label_style=ft.TextStyle(color=L.p.muted), keyboard_type=ft.KeyboardType.EMAIL)
    status = L.text(note, 13, L.p.mip_color, bold=True)
    rows = ft.Column(spacing=12)

    def fill():
        cards = [patient_card(nav, L, user.id, p, changed) for p in clinic.patients_of(user.id)]
        if not cards:
            cards = [L.card(L.muted("No patients yet. Add one above with their ExerAir email.", 13))]
        rows.controls = cards

    def changed(msg):
        status.value = msg
        fill()
        nav.page.update()

    def ask(e):
        try:
            r = clinic.request_access(user.id, email.value, "live")
            who = r["patient"]["name"]
            if r["status"] == "approved":
                msg = f"{who} already approved live access."
            elif r["created"]:
                msg = f"Request sent to {who}. It pops up on their screen."
            else:
                msg = f"Still waiting for {who} to answer."
            email.value = ""
        except Exception as ex:
            msg = str(ex)
            if "No ExerAir account" in msg:
                msg += f". This window is using {clinic.db_location()}"
        changed(msg)

    add_card = L.card(ft.Column([
        L.text("Add a patient", 17, bold=True),
        L.muted("They get a pop-up and decide. You start with live training.", 13),
        email,
        L.button("Request live access", ask, primary=True),
        status,
    ], spacing=12))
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
    return L.page([
        L.header(f"Hi, {first}", clinic_name),
        add_card,
        L.section("Your patients"),
        rows,
        L.muted(f"Database: {clinic.db_location()}", 10),
    ])
