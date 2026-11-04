import flet as ft


class MultiChips:
    """Multi-select chips: options = [(key, label), ...]"""

    def __init__(self, options, selected, on_bg, on_fg, off_bg, off_fg, on_change=None):
        self.values = set(selected)
        self._colors = (on_bg, on_fg, off_bg, off_fg)
        self._on_change = on_change
        self._chips = {}
        for key, label in options:
            self._chips[key] = ft.Container(
                content=ft.Text(label, size=13, weight=ft.FontWeight.W_600),
                padding=ft.Padding.symmetric(vertical=10, horizontal=14),
                border_radius=ft.BorderRadius.all(20),
                on_click=lambda e, k=key: self.toggle(k),
            )
        self._paint()
        self.control = ft.Row(list(self._chips.values()), wrap=True, spacing=8, run_spacing=8)

    def toggle(self, key):
        if key in self.values:
            self.values.discard(key)
        else:
            self.values.add(key)
        self._paint()
        self.control.update()
        if self._on_change:
            self._on_change(self.values)

    def _paint(self):
        on_bg, on_fg, off_bg, off_fg = self._colors
        for key, chip in self._chips.items():
            on = key in self.values
            chip.bgcolor = on_bg if on else off_bg
            chip.content.color = on_fg if on else off_fg
