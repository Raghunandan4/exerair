import flet as ft

from exerair.ui.theme import tokens as t


def auth_layout(title: str, subtitle: str, controls: list, on_back) -> ft.Control:
    body = ft.Column(
        [
            ft.Row(
                [ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=t.WHITE, on_click=on_back)]
            ),
            ft.Text(title, size=30, weight=ft.FontWeight.BOLD, color=t.WHITE),
            ft.Text(subtitle, size=15, color=ft.Colors.with_opacity(0.8, t.WHITE)),
            ft.Container(height=8),
            *controls,
        ],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=14,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[t.MAROON, t.MAROON_MID, t.MAROON_DARK],
        ),
        padding=ft.Padding.symmetric(vertical=12, horizontal=24),
        content=ft.SafeArea(content=body, expand=True),
    )
