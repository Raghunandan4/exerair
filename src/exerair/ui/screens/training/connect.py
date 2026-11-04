import asyncio

import flet as ft

from exerair.core.source import MockDeviceLink
from exerair.ui.components.core_orb import CoreOrb
from exerair.ui.theme.profiles import profile_for

MODES = {"mip": ("Inhale training", "MIP"), "mep": ("Exhale training", "MEP")}

COPY = {
    "idle": lambda name: ("Tap the core to connect", "Turn on your ExerAir core and keep it close to your phone."),
    "connecting": lambda name: ("Looking for your core\u2026", "This usually takes a few seconds."),
    "connected": lambda name: ("Core connected", name),
    "failed": lambda name: (
        "Couldn't reach your core",
        "Check that it is powered on and nearby, then tap the core to try again.",
    ),
}


def connect_view(nav, mode: str) -> ft.Control:
    page = nav.page
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    title_text, short = MODES[mode]
    accent = p.mip_color if mode == "mip" else p.mep_color
    if nav.state.link is None:
        nav.state.link = MockDeviceLink()
    link = nav.state.link

    def sz(x):
        return x * p.text_scale

    status = ft.Text(
        "", size=sz(22), weight=ft.FontWeight.W_800, color=p.header_text, text_align=ft.TextAlign.CENTER
    )
    hint = ft.Text(
        "", size=sz(14), color=ft.Colors.with_opacity(0.85, p.header_text), text_align=ft.TextAlign.CENTER
    )
    start_btn = ft.Button(
        content="Start training",
        bgcolor=accent,
        color="#FFFFFF",
        height=p.button_height,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
        visible=False,
        on_click=lambda e: nav.session_intro(mode),
    )
    disconnect_btn = ft.TextButton(
        content="Disconnect",
        style=ft.ButtonStyle(color=p.header_text),
        visible=False,
    )

    def apply(state: str, update: bool = True):
        status.value, hint.value = COPY[state](link.name)
        start_btn.visible = state == "connected"
        disconnect_btn.visible = state == "connected"
        if update:
            for ctl in (status, hint, start_btn, disconnect_btn):
                ctl.update()

    async def do_connect():
        try:
            orb.set_state("connecting")
            apply("connecting")
            ok = await link.connect()
            state = "connected" if ok else "failed"
            orb.set_state(state)
            apply(state)
            if ok:
                await asyncio.sleep(1.2)
                if alive["v"] and link.connected:
                    nav.session_intro(mode)
        except Exception:
            return  # screen was closed while connecting

    async def do_disconnect():
        try:
            await link.disconnect()
            orb.set_state("idle")
            apply("idle")
        except Exception:
            return

    def on_tap(e):
        if orb.state in ("idle", "failed"):
            page.run_task(do_connect)

    orb = CoreOrb(page, accent, on_tap, state="connected" if link.connected else "idle")
    disconnect_btn.on_click = lambda e: page.run_task(do_disconnect)
    apply(orb.state, update=False)

    alive = {"v": True}

    def leave(e=None):
        alive["v"] = False
        nav.home()

    async def auto_start():
        try:
            await asyncio.sleep(1.2)
            if alive["v"] and link.connected:
                nav.session_intro(mode)
        except Exception:
            return

    if link.connected:
        page.run_task(auto_start)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=leave),
            ft.Text(title_text, size=sz(24), weight=ft.FontWeight.W_800, color=p.header_text),
        ]
    )
    pill = ft.Container(
        padding=ft.Padding.symmetric(vertical=6, horizontal=14),
        border_radius=ft.BorderRadius.all(16),
        bgcolor=accent,
        content=ft.Text(
            f"{short}  \u00b7  {'Breathe in' if mode == 'mip' else 'Breathe out'}",
            size=sz(12),
            weight=ft.FontWeight.W_700,
            color="#FFFFFF",
        ),
    )

    body = ft.Column(
        [
            header,
            ft.Container(expand=True),
            ft.Column(
                [pill, orb.control, status, hint],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=14,
            ),
            ft.Container(expand=True),
            start_btn,
            disconnect_btn,
        ],
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    if len(p.bg_colors) > 1:
        bg = {
            "gradient": ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=list(p.bg_colors),
            )
        }
    else:
        bg = {"bgcolor": p.bg_colors[0]}
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=12, horizontal=20),
        content=ft.SafeArea(content=body, expand=True),
        **bg,
    )
