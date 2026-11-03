import flet as ft

from exerair.core.targets import today_progress
from exerair.ui.components.rings import ActivityRings
from exerair.ui.screens.moderator_home import moderator_view
from exerair.ui.theme import tokens as t
from exerair.ui.theme.profiles import profile_for


def dashboard_view(nav) -> ft.Control:
    if nav.state.user.role == "moderator":
        return moderator_view(nav)
    return _patient_view(nav)


def _patient_view(nav) -> ft.Control:
    page = nav.page
    user = nav.state.user
    p = profile_for(user.age_band)
    prog = today_progress(user)

    def sz(x):
        return x * p.text_scale

    def toast(text):
        return lambda e: page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    header = ft.Row(
        [
            ft.Column(
                [
                    ft.Text(
                        p.greeting.format(name=user.name.split()[0]),
                        size=sz(26),
                        weight=ft.FontWeight.BOLD,
                        color=t.MAROON,
                    ),
                    ft.Text(p.subtitle, size=sz(14), color=p.text),
                ],
                spacing=2,
                expand=True,
            ),
            ft.IconButton(icon=ft.Icons.LOGOUT, icon_color=t.MAROON, on_click=nav.logout),
        ],
        vertical_alignment=ft.CrossAxisAlignment.START,
    )

    rings = ActivityRings(
        page, prog.mip_pct, prog.mep_pct, p.ring_size, p.ring_stroke, t.MIP_COLOR, t.MEP_COLOR
    )

    def legend(color, label, pct, best):
        return ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(width=12, height=12, bgcolor=color, border_radius=ft.BorderRadius.all(6)),
                        ft.Text(label, size=sz(13), weight=ft.FontWeight.W_600, color=p.text),
                    ],
                    spacing=6,
                    alignment=ft.MainAxisAlignment.CENTER,
                ),
                ft.Text(f"{int(pct * 100)}% of goal", size=sz(18), weight=ft.FontWeight.BOLD, color=p.text),
                ft.Text(f"Best {best} cmH\u2082O", size=sz(12), color=p.text),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=2,
            expand=True,
        )

    ring_card = ft.Container(
        bgcolor=p.card_bg,
        border_radius=ft.BorderRadius.all(p.radius),
        padding=20,
        content=ft.Column(
            [
                ft.Container(content=rings.control, alignment=ft.Alignment.CENTER),
                ft.Row(
                    [
                        legend(t.MIP_COLOR, p.mip_label, prog.mip_pct, prog.best_mip),
                        legend(t.MEP_COLOR, p.mep_label, prog.mep_pct, prog.best_mep),
                    ],
                ),
                ft.Row(
                    [
                        ft.Icon(ft.Icons.LOCAL_FIRE_DEPARTMENT, color=t.MIP_COLOR, size=sz(20)),
                        ft.Text(f"{prog.streak_days}-day streak", size=sz(14), weight=ft.FontWeight.W_600, color=p.text),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=6,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            spacing=16,
        ),
    )

    def tile(icon, label, color, msg):
        return ft.Container(
            expand=True,
            height=p.tile_height,
            bgcolor=p.card_bg,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=14,
            on_click=toast(msg),
            content=ft.Row(
                [
                    ft.Icon(icon, color=color, size=sz(30)),
                    ft.Text(label, size=sz(15), weight=ft.FontWeight.W_600, color=p.text, expand=True),
                ],
                spacing=10,
            )
            if not p.grid
            else ft.Column(
                [
                    ft.Icon(icon, color=color, size=sz(32)),
                    ft.Text(label, size=sz(15), weight=ft.FontWeight.W_600, color=p.text),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        )

    tiles = [
        tile(ft.Icons.AIR, "Inhale training", t.MIP_COLOR, "Inhale training: step 5-6"),
        tile(ft.Icons.AIR, "Exhale training", t.MEP_COLOR, "Exhale training: step 5-6"),
        tile(ft.Icons.INSIGHTS, "History", t.MAROON, "History: step 7"),
        tile(ft.Icons.MEDICAL_SERVICES, "Consult a clinic", t.MAROON, "Consult flow: step 8"),
    ]
    if p.grid:
        menu = ft.Column([ft.Row(tiles[:2], spacing=12), ft.Row(tiles[2:], spacing=12)], spacing=12)
    else:
        menu = ft.Column(tiles, spacing=12)

    body = ft.Column(
        [header, ring_card, menu],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        bgcolor=p.bg,
        padding=ft.Padding.symmetric(vertical=12, horizontal=20),
        content=ft.SafeArea(content=body, expand=True),
    )
