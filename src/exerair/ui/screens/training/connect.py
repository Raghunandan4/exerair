import flet as ft

from exerair.core.source import MockDeviceLink
from exerair.ui.components.core_orb import CoreOrb
from exerair.ui.theme.profiles import profile_for

MODES = {"mip": ("Inhale training", "MIP"), "mep": ("Exhale training", "MEP")}

COPY = {
    "idle": lambda name: ("Tap the core to connect", "Turn on your ExerAir core and keep it close to your phone."),
    "connecting": lambda name: ("Looking for your core\u2026", "This usually takes a few seconds."),
    "connected": lambda name: ("Core connected", f"{name}  \u00b7  ready when you are"),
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

    # shown only while connected; nothing starts until the user presses it
    jump_btn = ft.Button(
        content="Level up your breathing game",
        bgcolor=accent,
        color="#FFFFFF",
        height=p.button_height,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
        visible=False,
        on_click=lambda e: nav.session_intro(mode),
    )
    not_ready_btn = ft.Container(
        height=p.button_height,
        border=ft.Border.all(2, p.header_text),
        border_radius=ft.BorderRadius.all(28),
        alignment=ft.Alignment.CENTER,
        visible=False,
        content=ft.Text("I'm not ready", size=sz(15), weight=ft.FontWeight.W_700, color=p.header_text),
    )

    def apply(state: str, update: bool = True):
        status.value, hint.value = COPY[state](link.name)
        connected = state == "connected"
        jump_btn.visible = connected
        not_ready_btn.visible = connected
        if update:
            for ctl in (status, hint, jump_btn, not_ready_btn):
                ctl.update()

    async def do_connect():
        try:
            orb.set_state("connecting")
            apply("connecting")
            ok = await link.connect()
            state = "connected" if ok else "failed"
            orb.set_state(state)
            apply(state)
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

    def confirm_disconnect(e=None):
        def yes(_):
            page.pop_dialog()
            page.run_task(do_disconnect)

        def no(_):
            page.pop_dialog()

        page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Disconnect from Core Module?"),
                content=ft.Text("You will need to tap the core to connect again."),
                actions=[ft.TextButton("No", on_click=no), ft.TextButton("Yes", on_click=yes)],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    not_ready_btn.on_click = confirm_disconnect
    apply(orb.state, update=False)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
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
            jump_btn,
            not_ready_btn,
        ],
        expand=True,
        spacing=10,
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
