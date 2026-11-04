import asyncio

import flet as ft

from exerair.services.assistant import SUGGESTIONS, reply as assistant_reply
from exerair.ui.components.chat import ChatPane
from exerair.ui.theme.profiles import profile_for


def assistant_view(nav, question: str | None = None) -> ft.Control:
    page = nav.page
    user = nav.state.user
    dark = nav.is_dark()
    p = profile_for(user.age_band, dark=dark)

    async def answer(text: str):
        try:
            pane.show_typing()
            await asyncio.sleep(0.9)
            pane.hide_typing()
            pane.add("them", assistant_reply(text))
        except Exception:
            return

    async def auto_ask():
        try:
            await asyncio.sleep(0.4)
            pane.send_text(question)
        except Exception:
            return

    pane = ChatPane(
        page,
        lambda text: page.run_task(answer, text),
        mine_bg=p.mip_color,
        theirs_bg="#2C2C2E" if dark else "#E9E9EB",
        theirs_fg="#FFFFFF" if dark else "#111111",
        muted=p.muted,
        input_bg=p.card_bg,
        input_fg=p.text,
        hint="Ask about ExerAir",
    )
    pane.add("them", "Hi! I'm the ExerAir Assistant. Ask me about connecting your core, goals, trophies or sharing data.", update=False)

    chips = ft.Row(
        [
            ft.Container(
                padding=ft.Padding.symmetric(vertical=8, horizontal=12),
                border_radius=ft.BorderRadius.all(16),
                bgcolor=ft.Colors.with_opacity(0.14, p.text),
                on_click=lambda e, q=q: pane.send_text(q),
                content=ft.Text(q, size=12, color=p.text, weight=ft.FontWeight.W_600),
            )
            for q in SUGGESTIONS
        ],
        wrap=True,
        spacing=8,
        run_spacing=8,
    )
    if question:
        page.run_task(auto_ask)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.consult),
            ft.Icon(ft.Icons.AUTO_AWESOME, color=p.mip_color),
            ft.Text("ExerAir Assistant", size=20, weight=ft.FontWeight.W_800, color=p.header_text),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    body = ft.Column(
        [
            header,
            ft.Text(
                "General help only, not medical advice. For emergencies call 911.",
                size=11,
                color=p.header_text,
            ),
            chips,
            pane.control,
        ],
        expand=True,
        spacing=8,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    if len(p.bg_colors) > 1:
        bg = {"gradient": ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=list(p.bg_colors))}
    else:
        bg = {"bgcolor": p.bg_colors[0]}
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=8, horizontal=14),
        content=ft.SafeArea(content=body, expand=True),
        **bg,
    )
