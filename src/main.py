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
    page.dark_theme = ft.Theme(color_scheme_seed=t.MAROON)
    page.window.width = 390
    page.window.height = 844

    nav = Navigator(page, AppState())
    try:
        page.on_platform_brightness_change = nav.on_platform_change
    except Exception:
        pass
    nav.welcome()


ft.run(main)
