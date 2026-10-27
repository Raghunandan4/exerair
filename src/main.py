import flet as ft
from exerair.ui.theme import tokens as t


def main(page: ft.Page):
    page.title = "ExerAir"
    page.bgcolor = t.BG
    page.padding = 24
    page.theme = ft.Theme(color_scheme_seed=t.MAROON)

    page.add(
        ft.Column(
            [
                ft.Text("ExerAir", size=36, weight=ft.FontWeight.BOLD, color=t.MAROON),
                ft.Text("Breathe. Train. Track.", size=18, color=t.TEXT),
                ft.Button("Get started"),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )


ft.run(main)
