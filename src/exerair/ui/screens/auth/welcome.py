import asyncio

import flet as ft

from exerair.ui.theme import tokens as t


def _ring(size: int, opacity: float) -> ft.Container:
    return ft.Container(
        width=size,
        height=size,
        border_radius=ft.BorderRadius.all(size / 2),
        border=ft.Border.all(2, ft.Colors.with_opacity(opacity, t.GOLD)),
        scale=1.0,
        animate_scale=ft.Animation(1800, ft.AnimationCurve.EASE_IN_OUT),
    )


def _logo(rings: list) -> ft.Control:
    core = ft.Container(
        width=104,
        height=104,
        border_radius=ft.BorderRadius.all(52),
        bgcolor=t.GOLD,
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(ft.Icons.AIR, size=52, color=t.MAROON_DARK),
    )
    return ft.Stack(
        [*rings, core],
        width=240,
        height=240,
        alignment=ft.Alignment.CENTER,
    )


async def _pulse(rings: list):
    big = False
    while True:
        big = not big
        try:
            for i, ring in enumerate(rings):
                ring.scale = (1.10 + 0.07 * i) if big else 1.0
                ring.update()
        except Exception:
            return
        await asyncio.sleep(1.8)


def welcome_view(page: ft.Page, on_signup, on_login) -> ft.Control:
    rings = [_ring(150, 0.55), _ring(190, 0.35), _ring(230, 0.18)]
    page.run_task(_pulse, rings)

    hero = ft.Column(
        [
            _logo(rings),
            ft.Text(
                "ExerAir",
                size=40,
                weight=ft.FontWeight.BOLD,
                color=t.WHITE,
            ),
            ft.Text(
                "Level up your breathing game.",
                size=17,
                color=ft.Colors.with_opacity(0.85, t.WHITE),
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=16,
    )

    actions = ft.Column(
        [
            ft.Button(
                content="Create account",
                bgcolor=t.GOLD,
                color=t.MAROON_DARK,
                height=t.BUTTON_HEIGHT,
                style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
                on_click=on_signup,
            ),
            ft.TextButton(
                content="I already have an account",
                style=ft.ButtonStyle(color=t.WHITE),
                on_click=on_login,
            ),
            ft.Text(
                "Your breathing data stays on your phone.",
                size=12,
                color=ft.Colors.with_opacity(0.6, t.WHITE),
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        spacing=10,
    )

    body = ft.Column(
        [
            ft.Container(expand=True),
            hero,
            ft.Container(expand=True),
            actions,
        ],
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[t.MAROON, t.MAROON_MID, t.MAROON_DARK],
        ),
        padding=ft.Padding.symmetric(vertical=24, horizontal=28),
        content=ft.SafeArea(content=body, expand=True),
    )
