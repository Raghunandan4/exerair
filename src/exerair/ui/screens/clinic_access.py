import flet as ft

from exerair.services import clinic
from exerair.ui.screens.clinic.look import Look

WHAT = {
    "live": "Watch your training live",
    "weekly": "Results: last 7 days",
    "monthly": "Results: last 30 days",
    "yearly": "Results: last 365 days",
    "all": "Results: all time",
}


def clinic_access_view(nav) -> ft.Control:
    """Patient side: answer clinic requests, take access back, see who looked at what."""
    L = Look(nav)
    user = nav.state.user
    pending = clinic.pending_for_patient(user.id)
    grants = clinic.grants_of_patient(user.id)
    log = clinic.access_log_for_patient(user.id, 15)

    def decide(rid, approve):
        def handler(e):
            clinic.decide(rid, user.id, approve)
            nav.clinic_access()
        return handler

    def revoke(rid):
        def handler(e):
            clinic.revoke(rid, user.id)
            nav.clinic_access()
        return handler

    pending_cards = [
        L.card(ft.Column(
            [
                L.text(r["clinic_name"], 17, bold=True),
                L.muted(f"{r['clinician_email']} wants: {WHAT[r['scope']]}", 13),
                ft.Row([L.button("Deny", decide(r["id"], False), expand=True), L.button("Approve", decide(r["id"], True), primary=True, expand=True)], spacing=10),
            ],
            spacing=10,
        ))
        for r in pending
    ] or [L.card(L.muted("No requests waiting.", 13))]

    grant_cards = [
        L.card(ft.Row(
            [
                ft.Column([L.text(g["clinic_name"], 16, bold=True), L.muted(WHAT[g["scope"]], 12)], spacing=2, expand=True),
                L.button("Take back", revoke(g["id"])),
            ],
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ))
        for g in grants
    ] or [L.card(L.muted("No clinic can see your data right now.", 13))]

    log_rows = [L.muted(f"{x['at']}  \u2022  {x['clinic_name']}: {x['what']}", 12) for x in log] or [L.muted("Nobody has looked at your data yet.", 13)]

    return L.page([
        L.header("Clinics", "Who can see your training", back=nav.consult),
        L.button("Find a clinic", lambda e: nav.clinic_find(), primary=True),
        L.section("Requests waiting"),
        *pending_cards,
        L.section("Clinics with access"),
        *grant_cards,
        L.section("Who looked at what"),
        L.card(ft.Column(log_rows, spacing=6)),
    ])
