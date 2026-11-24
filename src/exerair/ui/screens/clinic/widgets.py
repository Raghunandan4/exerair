import flet as ft

BG = "#0E1116"
CARD = "#171B22"
EDGE = "#2A303A"
TEXT = "#E8EAF0"
DIMC = "#9AA3B2"
GOLD = "#FFC627"
MAROON = "#8C1D40"
GREEN = "#3DDC84"
RED = "#FF6B6B"


def t(text, size=14, color=TEXT, bold=False, **kw):
    return ft.Text(
        str(text), size=size, color=color,
        weight=ft.FontWeight.BOLD if bold else ft.FontWeight.NORMAL, **kw,
    )


def card(content, padding=14, **kw):
    return ft.Container(
        content=content, padding=padding, bgcolor=CARD,
        border=ft.Border.all(1, EDGE), border_radius=ft.BorderRadius.all(10), **kw,
    )


def button(label, on_click=None, primary=False, enabled=True):
    bg = (MAROON if primary else "#232933") if enabled else "#1A1E25"
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=9, horizontal=14),
        bgcolor=bg,
        border=ft.Border.all(1, GOLD if primary and enabled else EDGE),
        border_radius=ft.BorderRadius.all(8),
        on_click=on_click if enabled else None,
        content=t(label, 13, TEXT if enabled else "#5E6675", True),
    )


def chip(text, color):
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=3, horizontal=9),
        bgcolor=ft.Colors.with_opacity(0.16, color),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.5, color)),
        border_radius=ft.BorderRadius.all(12),
        content=t(text, 11, color, True),
    )


def bar(frac, color, height=12):
    frac = max(0.0, min(1.0, frac))
    a = int(frac * 1000)
    return ft.Container(
        height=height, bgcolor="#232933", border_radius=ft.BorderRadius.all(6),
        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
        content=ft.Row(
            [ft.Container(expand=max(a, 1), bgcolor=color, visible=a > 0), ft.Container(expand=max(1000 - a, 1))],
            spacing=0,
        ),
    )


def shell(content):
    """Full-screen dark clinic page."""
    return ft.Container(
        expand=True, bgcolor=BG,
        content=ft.SafeArea(expand=True, content=ft.Container(content=content, padding=20, expand=True)),
    )


def alive(nav, token) -> bool:
    """True while the screen that started a refresh loop is still the one showing."""
    hooks = getattr(nav, "_clinic", None)
    return hooks is not None and hooks.token == token


def patient_header(nav, p, active):
    return ft.Row(
        [
            button("< Patients", lambda e: nav.clinic_home()),
            ft.Column([t(p["name"], 20, GOLD, True), t(p["email"], 12, DIMC)], spacing=2),
            ft.Container(expand=True),
            button("Live training", lambda e: nav.clinic_live(p), primary=active == "live"),
            button("Consultation", lambda e: nav.clinic_consult(p), primary=active == "consult"),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=10, wrap=True,
    )
