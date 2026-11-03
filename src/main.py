import flet as ft

from exerair.core.storage import db_path, init_db
from exerair.ui.router import Navigator
from exerair.ui.state import AppState
from exerair.ui.theme import tokens as t


def main(page: ft.Page):
    init_db()
    print("DB:", db_path())
    page.title = "ExerAir"
    page.padding = 0
    page.spacing = 0
    page.bgcolor = t.MAROON_DARK
    page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
    page.theme = ft.Theme(color_scheme_seed=t.MAROON)
    page.window.width = 390
    page.window.height = 844

    Navigator(page, AppState()).welcome()


ft.run(main)
