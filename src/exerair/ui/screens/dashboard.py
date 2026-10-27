import flet as ft

from exerair.ui.theme import tokens as t


def dashboard_view(nav) -> ft.Control:
    user = nav.state.user
    is_mod = user.role == "moderator"
    headline = "Moderator console" if is_mod else "Your dashboard"
    note = (
        "Patient lists and shared reports will appear here."
        if is_mod
        else "Rings, training menus and history come in the next steps."
    )
    body = ft.Column(
        [
            ft.Text(f"Hi, {user.name}", size=28, weight=ft.FontWeight.BOLD, color=t.MAROON),
            ft.Text(headline, size=18, color=t.TEXT),
            ft.Text(f"Role: {user.role}   |   Age group: {user.age_band}", size=13, color=t.TEXT),
            ft.Text(note, size=14, color=t.TEXT),
            ft.Container(expand=True),
            ft.Button(
                content="Log out",
                bgcolor=t.MAROON,
                color=t.WHITE,
                height=t.BUTTON_HEIGHT,
                on_click=nav.logout,
            ),
        ],
        expand=True,
        spacing=12,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        bgcolor=t.BG,
        padding=ft.Padding.symmetric(vertical=24, horizontal=24),
        content=ft.SafeArea(content=body, expand=True),
    )
