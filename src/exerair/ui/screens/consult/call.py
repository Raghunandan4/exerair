import asyncio

import flet as ft

from exerair.services.clinics import get_contact
from exerair.ui.components.avatar import avatar

RED = "#FF3B30"


class CallButton:
    def __init__(self, icon, label, on_click=None, size=64, danger=False, toggle=False):
        self.active = False
        self._danger, self._toggle, self._on_click, self._icon = danger, toggle, on_click, icon
        self.circle = ft.Container(
            width=size,
            height=size,
            border_radius=ft.BorderRadius.all(size / 2),
            alignment=ft.Alignment.CENTER,
            on_click=self.click,
        )
        self.icon = ft.Icon(icon, size=size * 0.42)
        self.circle.content = self.icon
        self._paint()
        self.control = ft.Column(
            [self.circle, ft.Text(label, size=11, color=ft.Colors.with_opacity(0.85, "#FFFFFF"))],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=6,
        )

    def _paint(self):
        if self._danger:
            self.circle.bgcolor, self.icon.color = RED, "#FFFFFF"
        elif self.active:
            self.circle.bgcolor, self.icon.color = "#FFFFFF", "#111111"
        else:
            self.circle.bgcolor, self.icon.color = ft.Colors.with_opacity(0.18, "#FFFFFF"), "#FFFFFF"

    def click(self, e):
        if self._toggle:
            self.active = not self.active
            self._paint()
            self.circle.update()
        if self._on_click:
            self._on_click(self.active)


def call_view(nav, contact_id: str, mode: str, share_id: int | None = None) -> ft.Control:
    page = nav.page
    c = get_contact(contact_id)
    video = mode == "video"
    state = {"ended": False, "secs": 0}

    status = ft.Text("Calling\u2026", size=16, color=ft.Colors.with_opacity(0.85, "#FFFFFF"))

    async def run():
        try:
            await asyncio.sleep(2.0)
            if state["ended"]:
                return
            status.value = "00:00"
            status.update()
            while not state["ended"]:
                await asyncio.sleep(1)
                state["secs"] += 1
                status.value = f"{state['secs'] // 60:02d}:{state['secs'] % 60:02d}"
                status.update()
        except Exception:
            return

    page.run_task(run)

    def end(_=None):
        state["ended"] = True
        secs = state["secs"]
        nav.consult()
        nav.toast(f"Call ended  \u00b7  {secs // 60:02d}:{secs % 60:02d}")

    end_btn = CallButton(ft.Icons.CALL_END, "End", end, size=72, danger=True)

    if not video:
        buttons = ft.Row(
            [
                CallButton(ft.Icons.MIC_OFF, "Mute", toggle=True).control,
                CallButton(ft.Icons.VOLUME_UP, "Speaker", toggle=True).control,
                CallButton(ft.Icons.VIDEOCAM, "Video", lambda a: nav.call(c.id, "video", share_id)).control,
                CallButton(ft.Icons.CHAT_BUBBLE, "Message", lambda a: nav.chat(c.id, share_id)).control,
            ],
            alignment=ft.MainAxisAlignment.SPACE_AROUND,
        )
        body = ft.Column(
            [
                ft.Text("ExerAir voice call", size=12, color=ft.Colors.with_opacity(0.6, "#FFFFFF")),
                ft.Container(height=24),
                avatar(c.name, c.color, 130),
                ft.Text(c.name, size=30, weight=ft.FontWeight.W_800, color="#FFFFFF", text_align=ft.TextAlign.CENTER),
                status,
                ft.Container(expand=True),
                buttons,
                ft.Container(height=18),
                ft.Row([end_btn.control], alignment=ft.MainAxisAlignment.CENTER),
                ft.Container(height=12),
            ],
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
        )
        gradient = ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=["#2B2F3A", "#0B0C10"])
    else:
        self_icon = ft.Icon(ft.Icons.PERSON, size=44, color=ft.Colors.with_opacity(0.8, "#FFFFFF"))
        self_view = ft.Container(
            right=0,
            top=56,
            width=96,
            height=136,
            border_radius=ft.BorderRadius.all(16),
            alignment=ft.Alignment.CENTER,
            border=ft.Border.all(2, ft.Colors.with_opacity(0.5, "#FFFFFF")),
            gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=["#5A5F6E", "#2B2F3A"]),
            content=self_icon,
        )

        def cam_toggle(active):
            self_icon.icon = ft.Icons.VIDEOCAM_OFF if active else ft.Icons.PERSON
            self_view.update()

        bar = ft.Container(
            left=0,
            right=0,
            bottom=8,
            padding=ft.Padding.symmetric(vertical=14, horizontal=10),
            border_radius=ft.BorderRadius.all(34),
            bgcolor=ft.Colors.with_opacity(0.45, "#000000"),
            content=ft.Row(
                [
                    CallButton(ft.Icons.FLIP_CAMERA_IOS, "Flip", size=56).control,
                    CallButton(ft.Icons.VIDEOCAM_OFF, "Camera", cam_toggle, size=56, toggle=True).control,
                    CallButton(ft.Icons.MIC_OFF, "Mute", size=56, toggle=True).control,
                    CallButton(ft.Icons.CALL_END, "End", end, size=56, danger=True).control,
                ],
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
            ),
        )
        remote = ft.Container(
            left=0,
            right=0,
            top=0,
            bottom=0,
            alignment=ft.Alignment.CENTER,
            content=ft.Column(
                [avatar(c.name, c.color, 150), ft.Text("Video is simulated in this demo", size=11, color=ft.Colors.with_opacity(0.6, "#FFFFFF"))],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            ),
        )
        top = ft.Container(
            left=0,
            top=8,
            content=ft.Column(
                [ft.Text(c.name, size=22, weight=ft.FontWeight.W_800, color="#FFFFFF"), status],
                spacing=2,
            ),
        )
        body = ft.Stack([remote, top, self_view, bar], expand=True)
        gradient = ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=[c.color, "#0B0C10"])

    return ft.Container(
        expand=True,
        gradient=gradient,
        padding=ft.Padding.symmetric(vertical=12, horizontal=18),
        content=ft.SafeArea(content=body, expand=True),
    )
