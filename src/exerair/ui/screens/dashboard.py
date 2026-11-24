import flet as ft

from exerair.services.history import sync_trophies, today_progress, trophy_summary
from exerair.ui.components.trophy import announce_trophies, trophy_highlight
from exerair.services.profile import get_profile
from exerair.ui.components.account_menu import show_account_menu
from exerair.ui.components.avatar import avatar
from exerair.ui.components.rings import ActivityRings
from exerair.ui.components.rounded_bar import RoundedBar
from exerair.ui.screens.moderator_home import moderator_view
from exerair.ui.theme.profiles import profile_for


def dashboard_view(nav) -> ft.Control:
    if nav.state.user.role == "moderator":
        return moderator_view(nav)
    return _patient_view(nav)


def _background(p) -> dict:
    if len(p.bg_colors) > 1:
        return {
            "gradient": ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER,
                end=ft.Alignment.BOTTOM_CENTER,
                colors=list(p.bg_colors),
            )
        }
    return {"bgcolor": p.bg_colors[0]}


def _patient_view(nav) -> ft.Control:
    page = nav.page
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    prog = today_progress(user)

    def sz(x):
        return x * p.text_scale

    def toast(text):
        return lambda e: page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    border = ft.Border.all(1, p.card_border) if p.card_border else None

    def card(content, padding=20):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=padding,
            content=content,
        )

    # ---- header ----
    title = ft.Column(
        [
            ft.Text(
                p.greeting.format(name=user.name.split()[0]),
                size=sz(28),
                weight=ft.FontWeight.W_800,
                color=p.header_text,
            ),
            ft.Text(p.subtitle, size=sz(14), color=p.header_text),
        ],
        spacing=2,
        expand=True,
    )
    header_items = [title]
    if p.mascot:
        header_items.append(
            ft.Container(
                width=56,
                height=56,
                bgcolor="#FFD23F",
                border_radius=ft.BorderRadius.all(28),
                alignment=ft.Alignment.CENTER,
                content=ft.Icon(ft.Icons.SENTIMENT_VERY_SATISFIED, size=36, color="#2B1B4D"),
            )
        )
    header_items.append(
        avatar(user.name, get_profile(user.id).avatar_color, 48, on_click=lambda e: show_account_menu(nav, p))
    )
    header = ft.Row(header_items, vertical_alignment=ft.CrossAxisAlignment.CENTER)

    # ---- streak ----
    n = prog.streak_days
    if p.streak_style == "stars":
        streak = ft.Column(
            [
                ft.Row(
                    [
                        ft.Icon(
                            ft.Icons.STAR if i < n else ft.Icons.STAR_BORDER,
                            color="#FFB800",
                            size=sz(26),
                        )
                        for i in range(7)
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=2,
                ),
                ft.Text(f"{n} days in a row!", size=sz(14), weight=ft.FontWeight.BOLD, color=p.text),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=4,
        )
    elif p.streak_style == "fire":
        streak = ft.Row(
            [
                ft.Icon(ft.Icons.LOCAL_FIRE_DEPARTMENT, color=p.mip_color, size=sz(22)),
                ft.Text(f"{n}-day streak", size=sz(14), weight=ft.FontWeight.W_600, color=p.text),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=6,
        )
    else:
        streak = ft.Text(
            f"{n} days in a row",
            size=sz(15),
            weight=ft.FontWeight.W_600,
            color=p.text,
            text_align=ft.TextAlign.CENTER,
        )

    # ---- progress ----
    if p.progress == "bars":

        def bar_block(color, label, pct, best):
            bar = RoundedBar(page, pct, color, ft.Colors.with_opacity(0.18, color), height=30)
            return ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(label, size=sz(15), weight=ft.FontWeight.BOLD, color=p.text, expand=True),
                            ft.Text(f"{int(pct * 100)}%", size=sz(18), weight=ft.FontWeight.BOLD, color=p.text),
                        ]
                    ),
                    bar.control,
                    ft.Text(f"Best {best} cmH\u2082O", size=sz(12), color=p.muted),
                ],
                spacing=8,
            )

        progress_card = card(
            ft.Column(
                [
                    bar_block(p.mip_color, p.mip_label, prog.mip_pct, prog.best_mip),
                    bar_block(p.mep_color, p.mep_label, prog.mep_pct, prog.best_mep),
                    streak,
                ],
                spacing=22,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            )
        )
    else:
        rings = ActivityRings(
            page, prog.mip_pct, prog.mep_pct, p.ring_size, p.ring_stroke, p.mip_color, p.mep_color
        )

        def legend(color, label, pct, best):
            return ft.Column(
                [
                    ft.Row(
                        [
                            ft.Container(width=12, height=12, bgcolor=color, border_radius=ft.BorderRadius.all(6)),
                            ft.Text(label, size=sz(13), weight=ft.FontWeight.W_600, color=p.text),
                        ],
                        spacing=6,
                        alignment=ft.MainAxisAlignment.CENTER,
                    ),
                    ft.Text(f"{int(pct * 100)}% of goal", size=sz(18), weight=ft.FontWeight.BOLD, color=p.text),
                    ft.Text(f"Best {best} cmH\u2082O", size=sz(12), color=p.muted),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=2,
                expand=True,
            )

        progress_card = card(
            ft.Column(
                [
                    ft.Container(content=rings.control, alignment=ft.Alignment.CENTER),
                    ft.Row(
                        [
                            legend(p.mip_color, p.mip_label, prog.mip_pct, prog.best_mip),
                            legend(p.mep_color, p.mep_label, prog.mep_pct, prog.best_mep),
                        ]
                    ),
                    streak,
                ],
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                spacing=16,
            )
        )

    # ---- menu tiles ----
    def tile(icon, label, idx, msg):
        filled = p.tile_colors is not None
        fg = "#FFFFFF" if filled else p.text
        icon_color = "#FFFFFF" if filled else p.tile_accents[idx]
        icon_ctl = ft.Icon(icon, color=icon_color, size=sz(32))
        text_ctl = ft.Text(label, size=sz(15), weight=ft.FontWeight.W_700, color=fg)
        inner = (
            ft.Column([icon_ctl, text_ctl], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
            if p.grid
            else ft.Row([icon_ctl, ft.Container(content=text_ctl, expand=True)], spacing=14)
        )
        return ft.Container(
            expand=True,
            height=p.tile_height,
            bgcolor=p.tile_colors[idx] if filled else p.card_bg,
            border=None if filled else border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=16,
            on_click=msg if callable(msg) else toast(msg),
            content=inner,
        )

    tiles = [
        tile(ft.Icons.AIR, "Inhale training", 0, lambda e: nav.training("mip")),
        tile(ft.Icons.AIR, "Exhale training", 1, lambda e: nav.training("mep")),
        tile(ft.Icons.INSIGHTS, "History", 2, nav.history),
        tile(ft.Icons.MEDICAL_SERVICES, "Consult a clinic", 3, nav.consult),
    ]
    if p.grid:
        menu = ft.Column([ft.Row(tiles[:2], spacing=12), ft.Row(tiles[2:], spacing=12)], spacing=12)
    else:
        menu = ft.Column(tiles, spacing=12)

    new_trophies = sync_trophies(user.id)
    trophy_card = trophy_highlight(page, p, trophy_summary(user.id), nav.trophies)
    if new_trophies:
        announce_trophies(nav, new_trophies)

    from exerair.ui.components.clinic_banner import build_clinic_banner

    clinic_banner = build_clinic_banner(nav, p, sz, border)

    body = ft.Column(
        [header, clinic_banner, progress_card, trophy_card, menu],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=12, horizontal=20),
        content=ft.SafeArea(content=body, expand=True),
        **_background(p),
    )
