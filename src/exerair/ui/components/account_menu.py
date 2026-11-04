import flet as ft

from exerair.services.profile import get_profile
from exerair.ui.components.avatar import avatar


def show_account_menu(nav, p) -> None:
    """Small box under the avatar: Profile, Settings, Log out (logs out immediately)."""
    page = nav.page
    user = nav.state.user
    data = get_profile(user.id)

    def go(action):
        def handler(e):
            page.pop_dialog()
            action()
        return handler

    def row(icon, label, action, color=None):
        c = color or p.text
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=12, horizontal=10),
            border_radius=ft.BorderRadius.all(12),
            on_click=go(action),
            content=ft.Row(
                [ft.Icon(icon, color=c, size=22), ft.Text(label, size=16, weight=ft.FontWeight.W_600, color=c)],
                spacing=14,
            ),
        )

    content = ft.Column(
        [
            ft.Row(
                [
                    avatar(user.name, data.avatar_color, 44),
                    ft.Column(
                        [
                            ft.Text(user.name, size=15, weight=ft.FontWeight.W_800, color=p.text),
                            ft.Text(user.email, size=11, color=p.muted),
                        ],
                        spacing=0,
                    ),
                ],
                spacing=12,
            ),
            ft.Divider(height=16),
            row(ft.Icons.PERSON, "Profile", nav.profile),
            row(ft.Icons.SETTINGS, "Settings", nav.settings),
            row(ft.Icons.LOGOUT, "Log out", nav.logout, color="#E53935"),
        ],
        tight=True,
        spacing=2,
        width=280,
    )
    page.show_dialog(ft.AlertDialog(content=content, bgcolor=p.card_bg))
