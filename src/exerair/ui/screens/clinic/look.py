import flet as ft

from exerair.services.profile import get_profile
from exerair.ui.components.account_menu import show_account_menu
from exerair.ui.components.avatar import avatar
from exerair.ui.theme.profiles import profile_for

GOOD = "#2E9E6B"
WARN = "#D99A00"
BAD = "#D64545"
FALLBACK_AVATAR = "#8C1D40"


def avatar_color(user_id):
    try:
        return get_profile(user_id).avatar_color
    except Exception:
        return FALLBACK_AVATAR


class Look:
    """Same colours, cards, text sizes and header as the adult dashboard, so clinic screens match the app."""

    def __init__(self, nav):
        self.nav = nav
        self.user = nav.state.user
        self.p = profile_for(self.user.age_band, dark=nav.is_dark())

    def sz(self, x):
        return x * self.p.text_scale

    def background(self) -> dict:
        p = self.p
        if len(p.bg_colors) > 1:
            return {
                "gradient": ft.LinearGradient(
                    begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=list(p.bg_colors),
                )
            }
        return {"bgcolor": p.bg_colors[0]}

    def border(self):
        return ft.Border.all(1, self.p.card_border) if self.p.card_border else None

    def text(self, value, size=14, color=None, bold=False, **kw):
        return ft.Text(
            str(value), size=self.sz(size), color=color or self.p.text,
            weight=ft.FontWeight.W_700 if bold else ft.FontWeight.W_400, **kw,
        )

    def muted(self, value, size=12, **kw):
        return self.text(value, size, self.p.muted, **kw)

    def card(self, content, padding=18, **kw):
        p = self.p
        return ft.Container(
            bgcolor=p.card_bg, border=self.border(), border_radius=ft.BorderRadius.all(p.radius),
            padding=padding, content=content, **kw,
        )

    def button(self, label, on_click=None, primary=False, enabled=True, expand=False):
        p = self.p
        if not enabled:
            bg, fg = ft.Colors.with_opacity(0.08, p.text), p.muted
        elif primary:
            bg, fg = p.mip_color, "#FFFFFF"
        else:
            bg, fg = ft.Colors.with_opacity(0.14, p.text), p.text
        return ft.Container(
            expand=expand,
            padding=ft.Padding.symmetric(vertical=12, horizontal=16),
            bgcolor=bg,
            border_radius=ft.BorderRadius.all(p.radius),
            alignment=ft.Alignment.CENTER,
            on_click=on_click if enabled else None,
            content=ft.Text(label, size=self.sz(14), weight=ft.FontWeight.W_700, color=fg),
        )

    def chip(self, label, color):
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=3, horizontal=10),
            bgcolor=ft.Colors.with_opacity(0.16, color),
            border_radius=ft.BorderRadius.all(12),
            content=ft.Text(label, size=self.sz(11), weight=ft.FontWeight.W_700, color=color),
        )

    def bar(self, frac, color, height=12):
        a = int(max(0.0, min(1.0, frac)) * 1000)
        return ft.Container(
            height=height, bgcolor=ft.Colors.with_opacity(0.18, color),
            border_radius=ft.BorderRadius.all(height / 2),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Row(
                [ft.Container(expand=max(a, 1), bgcolor=color, visible=a > 0), ft.Container(expand=max(1000 - a, 1))],
                spacing=0,
            ),
        )

    def header(self, title, subtitle="", back=None):
        p = self.p
        items = []
        if back is not None:
            items.append(ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=back))
        lines = [ft.Text(title, size=self.sz(26), weight=ft.FontWeight.W_800, color=p.header_text)]
        if subtitle:
            lines.append(ft.Text(subtitle, size=self.sz(14), color=p.header_text))
        items.append(ft.Column(lines, spacing=2, expand=True))
        items.append(
            avatar(self.user.name, avatar_color(self.user.id), 48, on_click=lambda e: show_account_menu(self.nav, p))
        )
        return ft.Row(items, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def section(self, label):
        return ft.Text(label, size=self.sz(16), weight=ft.FontWeight.W_700, color=self.p.header_text)

    def page(self, controls):
        body = ft.Column(
            controls, expand=True, scroll=ft.ScrollMode.AUTO, spacing=18,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        return ft.Container(
            expand=True,
            padding=ft.Padding.symmetric(vertical=12, horizontal=20),
            content=ft.SafeArea(content=body, expand=True),
            **self.background(),
        )

    def patient_tabs(self, patient, active):
        nav = self.nav
        return ft.Row(
            [
                self.button("Live training", lambda e: nav.clinic_live(patient), primary=active == "live", expand=True),
                self.button("Consultation", lambda e: nav.clinic_consult(patient), primary=active == "consult", expand=True),
            ],
            spacing=10,
        )


def alive(nav, token) -> bool:
    """True while the screen that started a refresh loop is still showing."""
    hooks = getattr(nav, "_clinic", None)
    return hooks is not None and hooks.token == token
