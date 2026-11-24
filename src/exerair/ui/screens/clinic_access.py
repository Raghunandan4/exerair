import flet as ft

from exerair.services import clinic

MAROON = "#8C1D40"
WHAT = {
    "live": "Watch your training live",
    "weekly": "Results: last 7 days",
    "monthly": "Results: last 30 days",
    "yearly": "Results: last 365 days",
    "all": "Results: all time",
}


def button(label, on_click, primary=False):
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=8, horizontal=14),
        bgcolor=MAROON if primary else ft.Colors.with_opacity(0.10, ft.Colors.ON_SURFACE),
        border_radius=ft.BorderRadius.all(8),
        on_click=on_click,
        content=ft.Text(label, weight=ft.FontWeight.BOLD, color="#FFFFFF" if primary else None),
    )


def box(content):
    return ft.Container(
        content=content,
        padding=14,
        border=ft.Border.all(1, ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
        border_radius=ft.BorderRadius.all(10),
    )


def clinic_access_view(nav) -> ft.Control:
    """Patient side: answer clinic requests, take access back, and see who looked at what."""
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
        box(
            ft.Column(
                [
                    ft.Text(r["clinic_name"], size=16, weight=ft.FontWeight.BOLD),
                    ft.Text(f"{r['clinician_email']} wants: {WHAT[r['scope']]}"),
                    ft.Row([button("Approve", decide(r["id"], True), True), button("Deny", decide(r["id"], False))], spacing=10),
                ],
                spacing=8,
            )
        )
        for r in pending
    ] or [ft.Text("No requests waiting.", opacity=0.7)]

    grant_cards = [
        box(
            ft.Row(
                [
                    ft.Column(
                        [ft.Text(g["clinic_name"], weight=ft.FontWeight.BOLD), ft.Text(WHAT[g["scope"]], size=12, opacity=0.8)],
                        spacing=2, expand=True,
                    ),
                    button("Take back", revoke(g["id"])),
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
        for g in grants
    ] or [ft.Text("No clinic can see your data right now.", opacity=0.7)]

    log_rows = [
        ft.Text(f"{l['at']}  -  {l['clinic_name']}: {l['what']}", size=12) for l in log
    ] or [ft.Text("Nobody has looked at your data yet.", opacity=0.7)]

    return ft.Container(
        expand=True,
        padding=16,
        content=ft.SafeArea(
            expand=True,
            content=ft.Column(
                [
                    ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=nav.home), ft.Text("Clinic access", size=22, weight=ft.FontWeight.BOLD)]),
                    ft.Text("Requests waiting", size=14, weight=ft.FontWeight.BOLD),
                    *pending_cards,
                    ft.Text("Clinics with access", size=14, weight=ft.FontWeight.BOLD),
                    *grant_cards,
                    ft.Text("Who looked at what", size=14, weight=ft.FontWeight.BOLD),
                    box(ft.Column(log_rows, spacing=4)),
                ],
                spacing=12,
                scroll=ft.ScrollMode.AUTO,
                expand=True,
            ),
        ),
    )
