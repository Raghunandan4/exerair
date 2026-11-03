import flet as ft


class SegTabs:
    def __init__(self, options, value, on_change, active_bg, active_fg, inactive_fg, track_bg):
        self.value = value
        self._on_change = on_change
        self._colors = (active_bg, active_fg, inactive_fg)
        self._items = {}
        for key, label in options:
            self._items[key] = ft.Container(
                expand=True,
                padding=ft.Padding.symmetric(vertical=10, horizontal=4),
                border_radius=ft.BorderRadius.all(20),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(label, size=13, weight=ft.FontWeight.W_700),
                on_click=lambda e, k=key: self.select(k),
            )
        self._paint()
        self.control = ft.Container(
            bgcolor=track_bg,
            border_radius=ft.BorderRadius.all(24),
            padding=4,
            content=ft.Row(list(self._items.values()), spacing=2),
        )

    def select(self, key):
        if key == self.value:
            return
        self.value = key
        self._paint()
        self.control.update()
        self._on_change(key)

    def _paint(self):
        active_bg, active_fg, inactive_fg = self._colors
        for key, item in self._items.items():
            on = key == self.value
            item.bgcolor = active_bg if on else None
            item.content.color = active_fg if on else inactive_fg
