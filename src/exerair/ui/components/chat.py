import flet as ft


class ChatPane:
    """iMessage-style list + input bar. Senders: 'me', 'them', 'system'."""

    def __init__(self, page, on_send, *, mine_bg, theirs_bg, theirs_fg, muted, input_bg, input_fg, hint="Message"):
        self.page = page
        self._on_send = on_send
        self._mine_bg, self._theirs_bg, self._theirs_fg, self._muted = mine_bg, theirs_bg, theirs_fg, muted
        self._typing = None
        self.list = ft.ListView(
            expand=True, spacing=6, auto_scroll=True, padding=ft.Padding.symmetric(vertical=8, horizontal=2)
        )
        self.field = ft.TextField(
            hint_text=hint,
            expand=True,
            filled=True,
            fill_color=input_bg,
            color=input_fg,
            border_radius=22,
            border_width=0,
            content_padding=ft.Padding.symmetric(vertical=10, horizontal=16),
            on_submit=self._submit,
        )
        self.send_btn = ft.IconButton(
            icon=ft.Icons.ARROW_UPWARD, icon_color="#FFFFFF", bgcolor=mine_bg, on_click=self._submit
        )
        self.control = ft.Column(
            [self.list, ft.Row([self.field, self.send_btn], vertical_alignment=ft.CrossAxisAlignment.CENTER)],
            expand=True,
            spacing=8,
        )

    def _bubble(self, sender: str, text: str) -> ft.Control:
        if sender == "system":
            return ft.Container(
                alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(vertical=6, horizontal=12),
                content=ft.Text(text, size=11, color=self._muted, text_align=ft.TextAlign.CENTER),
            )
        mine = sender == "me"
        maxw = (self.page.width or 390) * 0.72
        width = min(maxw, max(48.0, len(text) * 8.0 + 32))
        radius = ft.BorderRadius(
            top_left=18, top_right=18, bottom_left=18 if mine else 4, bottom_right=4 if mine else 18
        )
        bubble = ft.Container(
            width=width,
            padding=ft.Padding.symmetric(vertical=9, horizontal=14),
            bgcolor=self._mine_bg if mine else self._theirs_bg,
            border_radius=radius,
            content=ft.Text(text, size=15, color="#FFFFFF" if mine else self._theirs_fg),
        )
        return ft.Row([bubble], alignment=ft.MainAxisAlignment.END if mine else ft.MainAxisAlignment.START)

    def add(self, sender: str, text: str, update: bool = True):
        self.list.controls.append(self._bubble(sender, text))
        if update:
            self.list.update()

    def show_typing(self):
        self._typing = self._bubble("them", "\u2022 \u2022 \u2022")
        self.list.controls.append(self._typing)
        self.list.update()

    def hide_typing(self):
        if self._typing in self.list.controls:
            self.list.controls.remove(self._typing)
            self.list.update()
        self._typing = None

    def send_text(self, text: str):
        text = (text or "").strip()
        if text:
            self.add("me", text)
            self._on_send(text)

    def _submit(self, e):
        text = (self.field.value or "").strip()
        if not text:
            return
        self.field.value = ""
        self.field.update()
        self.send_text(text)
