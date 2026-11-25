import flet as ft

from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.components.avatar import avatar
from exerair.ui.components.clinic_banner import build_clinic_banner
from exerair.ui.components.clinic_finder import ClinicFinder
from exerair.ui.screens.clinic.look import Look

try:
    from exerair.services.assistant import SUGGESTIONS
except Exception:
    SUGGESTIONS = ("How do I connect with a clinic?",)
try:
    from exerair.services.clinics import list_contacts
except Exception:
    list_contacts = lambda *a: []
try:
    from exerair.services.consult import describe_share, list_active_shares, revoke_share
except Exception:
    describe_share = lambda s: ""
    list_active_shares = lambda uid: []
    revoke_share = lambda *a: None

STATUS_COLOR = {"available": "#2DB84D", "busy": "#E0A100", "offline": "#8A8F98"}
STATUS_LABEL = {"available": "Available now", "busy": "Busy", "offline": "Offline"}


def _section(L, label):
    if hasattr(L, "section"):
        return L.section(label)
    return ft.Text(label, size=L.sz(18), weight=ft.FontWeight.W_800, color=L.p.text)


def hub_view(nav) -> ft.Control:
    """Consult a clinic: two doctors first, then clinicians (Clinics bar and Find a clinic), then sharing and the assistant."""
    L = Look(nav)
    p = L.p
    user = nav.state.user

    try:
        contacts = list(list_contacts())
    except TypeError:
        contacts = list(list_contacts(user.id))
    doctors = [c for c in contacts if getattr(c, "kind", "") == "doctor"][:2]

    def action(c, icon, label, method):
        enabled = not (c.status == "offline" and method != "chat")
        return ft.Container(
            expand=True, padding=ft.Padding.symmetric(vertical=10, horizontal=6),
            border_radius=ft.BorderRadius.all(14), bgcolor=ft.Colors.with_opacity(0.14, c.color),
            opacity=1.0 if enabled else 0.4,
            on_click=(lambda e: nav.share(c.id, method)) if enabled else None,
            content=ft.Row(
                [ft.Icon(icon, size=L.sz(18), color=c.color),
                 ft.Text(label, size=L.sz(12), weight=ft.FontWeight.W_700, color=p.text)],
                alignment=ft.MainAxisAlignment.CENTER, spacing=6,
            ),
        )

    def doctor_card(c):
        return L.card(ft.Column([
            ft.Row([
                avatar(c.name, c.color, 48),
                ft.Column([L.text(c.name, 16, bold=True), L.muted(f"{c.role}  \u2022  {c.org}")], spacing=2, expand=True),
                L.chip(STATUS_LABEL.get(c.status, c.status), STATUS_COLOR.get(c.status, p.muted)),
            ], spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            L.muted(c.blurb, 12),
            ft.Row([
                action(c, ft.Icons.CHAT_BUBBLE, "Chat", "chat"),
                action(c, ft.Icons.CALL, "Voice", "voice"),
                action(c, ft.Icons.VIDEOCAM, "Video", "video"),
            ], spacing=8),
        ], spacing=10))

    border = L.border() if hasattr(L, "border") else None
    clinics_bar = build_clinic_banner(nav, p, L.sz, border)
    finder = ClinicFinder(nav)
    get_hooks(nav).starter = finder.loop

    def stop(share_id):
        def handler(e):
            try:
                revoke_share(user.id, share_id)
            except TypeError:
                revoke_share(share_id)
            nav.consult()
        return handler

    try:
        shares = list(list_active_shares(user.id))
    except Exception:
        shares = []
    share_cards = [
        L.card(ft.Row([
            ft.Column([L.text("Sharing with a doctor", 13, bold=True), L.muted(describe_share(s), 11)], spacing=2, expand=True),
            L.button("Stop sharing", stop(s.id)),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER), padding=14)
        for s in shares
    ]

    chips = [
        ft.Container(
            padding=ft.Padding.symmetric(vertical=8, horizontal=12), border_radius=ft.BorderRadius.all(16),
            bgcolor=ft.Colors.with_opacity(0.22, "#FFFFFF"), on_click=lambda e, q=q: nav.assistant(q),
            content=ft.Text(q, size=L.sz(12), color="#FFFFFF", weight=ft.FontWeight.W_600),
        )
        for q in SUGGESTIONS
    ]
    assistant_card = ft.Container(
        border_radius=ft.BorderRadius.all(p.radius), padding=18,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT, colors=[p.mip_color, p.mep_color]),
        content=ft.Column([
            ft.Row([
                ft.Icon(ft.Icons.AUTO_AWESOME, color="#FFFFFF", size=L.sz(26)),
                ft.Text("ExerAir Assistant", size=L.sz(18), weight=ft.FontWeight.W_800, color="#FFFFFF"),
            ], spacing=10),
            ft.Text("Quick answers about your device, goals, clinics and sharing. General help only, not medical advice.",
                    size=L.sz(12), color="#FFFFFF"),
            ft.Row(chips, spacing=8, run_spacing=8, wrap=True),
            ft.Container(
                padding=ft.Padding.symmetric(vertical=12, horizontal=16), border_radius=ft.BorderRadius.all(p.radius),
                bgcolor="#FFFFFF", alignment=ft.Alignment.CENTER, on_click=lambda e: nav.assistant(),
                content=ft.Text("Ask the assistant", size=L.sz(14), weight=ft.FontWeight.W_700, color=p.mip_color),
            ),
        ], spacing=12),
    )

    return L.page([
        L.header("Consult a clinic", "Doctors, clinicians and sharing", back=nav.home),
        _section(L, "Doctors"),
        *[doctor_card(c) for c in doctors],
        _section(L, "Clinicians"),
        clinics_bar,
        finder.control,
        *([_section(L, "Active sharing with doctors"), *share_cards] if share_cards else []),
        assistant_card,
    ])
