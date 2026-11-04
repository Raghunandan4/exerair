import asyncio

import flet as ft

from exerair.services.clinics import get_contact
from exerair.services.consult import (
    add_message,
    announce_share,
    chat_history,
    contact_reply,
    get_share,
)
from exerair.ui.components.avatar import avatar
from exerair.ui.components.chat import ChatPane
from exerair.ui.theme.profiles import profile_for


def chat_view(nav, contact_id: str, share_id: int | None = None) -> ft.Control:
    page = nav.page
    user = nav.state.user
    dark = nav.is_dark()
    p = profile_for(user.age_band, dark=dark)
    contact = get_contact(contact_id)
    share = get_share(user.id, share_id) if share_id else None
    if share:
        announce_share(user.id, contact.id, share)

    async def reply(text: str):
        try:
            pane.show_typing()
            await asyncio.sleep(1.2 + min(len(text) / 80, 1.5))
            pane.hide_typing()
            out = contact_reply(contact, text)
            add_message(user.id, contact.id, "them", out)
            pane.add("them", out)
        except Exception:
            return

    async def greet():
        try:
            await asyncio.sleep(1.0)
            pane.show_typing()
            await asyncio.sleep(1.4)
            pane.hide_typing()
            out = f"Hi {user.name.split()[0]}, thanks for reaching out. I can see what you shared and will review it."
            add_message(user.id, contact.id, "them", out)
            pane.add("them", out)
        except Exception:
            return

    def on_send(text: str):
        add_message(user.id, contact.id, "me", text)
        page.run_task(reply, text)

    pane = ChatPane(
        page,
        on_send,
        mine_bg="#0A7AFF",
        theirs_bg="#2C2C2E" if dark else "#E9E9EB",
        theirs_fg="#FFFFFF" if dark else "#111111",
        muted=p.muted,
        input_bg=p.card_bg,
        input_fg=p.text,
        hint="Message",
    )
    history = chat_history(user.id, contact.id)
    for m in history:
        pane.add(m.sender, m.text, update=False)
    if not any(m.sender == "them" for m in history):
        page.run_task(greet)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.CHEVRON_LEFT, icon_color="#0A7AFF", on_click=nav.consult),
            ft.Column(
                [avatar(contact.name, contact.color, 40), ft.Text(contact.name, size=11, color=p.text)],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                expand=True,
            ),
            ft.IconButton(icon=ft.Icons.PHONE, icon_color="#0A7AFF", on_click=lambda e: nav.call(contact.id, "voice", share_id)),
            ft.IconButton(icon=ft.Icons.VIDEOCAM, icon_color="#0A7AFF", on_click=lambda e: nav.call(contact.id, "video", share_id)),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    body = ft.Column(
        [
            header,
            ft.Text("Demo conversation. Replies are simulated.", size=10, color=p.muted, text_align=ft.TextAlign.CENTER),
            pane.control,
        ],
        expand=True,
        spacing=4,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        bgcolor=p.bg_colors[0],
        padding=ft.Padding.symmetric(vertical=8, horizontal=12),
        content=ft.SafeArea(content=body, expand=True),
    )
