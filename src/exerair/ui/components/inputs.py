import flet as ft

from exerair.ui.theme import tokens as t


def text_field(label: str, password: bool = False) -> ft.TextField:
    return ft.TextField(
        label=label,
        password=password,
        can_reveal_password=password,
        filled=True,
        fill_color=ft.Colors.with_opacity(0.95, t.WHITE),
        color=t.TEXT,
        border_radius=14,
        border_width=0,
    )


def error_text() -> ft.Text:
    return ft.Text("", size=13, color="#FFB4A9", visible=False)


def primary_button(label: str, on_click) -> ft.Button:
    return ft.Button(
        content=label,
        bgcolor=t.GOLD,
        color=t.MAROON_DARK,
        height=t.BUTTON_HEIGHT,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
        on_click=on_click,
    )


class ChoiceChips:
    """Single-select chips: options = [(key, label), ...]"""

    def __init__(self, options, value):
        self.value = value
        self._chips = {}
        for key, label in options:
            chip = ft.Container(
                content=ft.Text(label, size=13, weight=ft.FontWeight.W_600),
                padding=ft.Padding.symmetric(vertical=10, horizontal=14),
                border_radius=ft.BorderRadius.all(20),
                on_click=lambda e, k=key: self.select(k),
            )
            self._chips[key] = chip
        self._paint()
        self.control = ft.Row(list(self._chips.values()), wrap=True, spacing=8, run_spacing=8)

    def select(self, key):
        self.value = key
        self._paint()
        self.control.update()

    def _paint(self):
        for key, chip in self._chips.items():
            on = key == self.value
            chip.bgcolor = t.GOLD if on else ft.Colors.with_opacity(0.15, t.WHITE)
            chip.content.color = t.MAROON_DARK if on else t.WHITE
