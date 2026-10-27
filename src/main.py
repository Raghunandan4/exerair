import flet as ft

from exerair.ui.screens.auth.welcome import welcome_view
from exerair.ui.theme import tokens as t


def main(page: ft.Page):
    page.title = "ExerAir"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = t.MAROON_DARK
    page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
    page.theme = ft.Theme(color_scheme_seed=t.MAROON)
    page.window.width = 390
    page.window.height = 844

    def note(text):
        page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    page.add(
        welcome_view(
            page,
            on_signup=lambda e: note("Signup screen comes in step 3"),
            on_login=lambda e: note("Login screen comes in step 3"),
        )
    )


ft.run(main)
