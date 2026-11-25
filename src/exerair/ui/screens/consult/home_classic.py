import flet as ft

from exerair.services.assistant import SUGGESTIONS
from exerair.services.clinics import get_contact, list_contacts
from exerair.services.consult import describe_share, list_active_shares, revoke_share
from exerair.ui.components.avatar import avatar
from exerair.ui.theme.profiles import profile_for

STATUS_COLOR = {"available": "#2DB84D", "busy": "#E0A100", "offline": "#8A8F98"}
STATUS_LABEL = {"available": "Available now", "busy": "Busy", "offline": "Offline"}


def consult_view(nav) -> ft.Control:
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    border = ft.Border.all(1, p.card_border) if p.card_border else None

    def sz(x):
        return x * p.text_scale

    def action(c, icon, label, method):
        enabled = not (c.status == "offline" and method != "chat")
        return ft.Container(
            expand=True,
            padding=ft.Padding.symmetric(vertical=10, horizontal=6),
            border_radius=ft.BorderRadius.all(14),
            bgcolor=ft.Colors.with_opacity(0.14, c.color),
            opacity=1.0 if enabled else 0.4,
            on_click=(lambda e: nav.share(c.id, method)) if enabled else None,
            content=ft.Row(
                [ft.Icon(icon, size=sz(18), color=c.color), ft.Text(label, size=sz(12), weight=ft.FontWeight.W_700, color=p.text)],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=6,
            ),
        )

    def contact_card(c):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=16,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            avatar(c.name, c.color, 52),
                            ft.Column(
                                [
                                    ft.Text(c.name, size=sz(16), weight=ft.FontWeight.W_800, color=p.text),
                                    ft.Text(f"{c.role}  \u00b7  {c.org}", size=sz(12), color=p.muted),
                                    ft.Row(
                                        [
                                            ft.Container(width=8, height=8, bgcolor=STATUS_COLOR[c.status], border_radius=ft.BorderRadius.all(4)),
                                            ft.Text(STATUS_LABEL[c.status], size=sz(11), color=p.muted),
                                        ],
                                        spacing=6,
                                    ),
                                ],
                                spacing=2,
                                expand=True,
                            ),
                        ],
                        spacing=12,
                    ),
                    ft.Row(
                        [
                            action(c, ft.Icons.CHAT_BUBBLE, "Chat", "chat"),
                            action(c, ft.Icons.PHONE, "Voice", "voice"),
                            action(c, ft.Icons.VIDEOCAM, "Video", "video"),
                        ],
                        spacing=8,
                    ),
                ],
                spacing=12,
            ),
        )

    def heading(text):
        return ft.Text(text, size=sz(18), weight=ft.FontWeight.W_800, color=p.header_text)

    contacts = list_contacts()
    doctors = [contact_card(c) for c in contacts if c.kind == "doctor"]
    clinics = [contact_card(c) for c in contacts if c.kind == "clinic"]

    # ---- active sharing ----
    shares = list_active_shares(user.id)

    def stop(share_id):
        def handler(e):
            revoke_share(user.id, share_id)
            nav.consult()
            nav.toast("Stopped sharing")
        return handler

    share_rows = []
    for s in shares:
        c = get_contact(s.contact_id)
        share_rows.append(
            ft.Container(
                bgcolor=p.card_bg,
                border=border,
                border_radius=ft.BorderRadius.all(p.radius),
                padding=14,
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(f"{c.name}  \u00b7  {s.method.title()}", size=sz(14), weight=ft.FontWeight.W_700, color=p.text),
                                ft.Text(describe_share(s), size=sz(11), color=p.muted),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.TextButton(content="Stop sharing", style=ft.ButtonStyle(color=p.mip_color), on_click=stop(s.id)),
                    ]
                ),
            )
        )

    # ---- assistant card ----
    chips = [
        ft.Container(
            padding=ft.Padding.symmetric(vertical=8, horizontal=12),
            border_radius=ft.BorderRadius.all(16),
            bgcolor=ft.Colors.with_opacity(0.22, "#FFFFFF"),
            on_click=lambda e, q=q: nav.assistant(q),
            content=ft.Text(q, size=sz(12), color="#FFFFFF", weight=ft.FontWeight.W_600),
        )
        for q in SUGGESTIONS
    ]
    assistant_card = ft.Container(
        border_radius=ft.BorderRadius.all(p.radius),
        padding=18,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT, colors=[p.mip_color, p.mep_color]
        ),
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.AUTO_AWESOME, color="#FFFFFF", size=sz(26)),
                        ft.Text("ExerAir Assistant", size=sz(18), weight=ft.FontWeight.W_800, color="#FFFFFF"),
                    ],
                    spacing=10,
                ),
                ft.Text(
                    "Quick answers about your device, goals and the app. General help only, not medical advice.",
                    size=sz(12),
                    color="#FFFFFF",
                ),
                ft.Row(chips, wrap=True, spacing=8, run_spacing=8),
                ft.Button(
                    content="Ask the assistant",
                    bgcolor="#FFFFFF",
                    color="#111111",
                    height=p.button_height,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
                    on_click=lambda e: nav.assistant(None),
                ),
            ],
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        ),
    )

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
            ft.Text("Consult", size=sz(26), weight=ft.FontWeight.W_800, color=p.header_text),
        ]
    )
    sections = [header, heading("Doctors"), *doctors, heading("Clinics"), *clinics]
    if share_rows:
        sections += [heading("Active sharing"), *share_rows]
    sections += [
        ft.Text("Demo directory. Contacts and replies are simulated.", size=sz(11), color=p.header_text),
        assistant_card,
        ft.Container(height=12),
    ]
    body = ft.Column(
        sections,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    if len(p.bg_colors) > 1:
        bg = {"gradient": ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=list(p.bg_colors))}
    else:
        bg = {"bgcolor": p.bg_colors[0]}
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=12, horizontal=20),
        content=ft.SafeArea(content=body, expand=True),
        **bg,
    )
