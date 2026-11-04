from datetime import datetime

import flet as ft

from exerair.services.history import get_history, trophy_summary
from exerair.services.profile import get_profile, member_since
from exerair.ui.components.avatar import avatar
from exerair.ui.theme.profiles import profile_for

AGE_LABEL = {"child": "Under 13", "adult": "13 - 64", "senior": "65+"}


def _fmt_time(seconds: int) -> str:
    h, m = divmod(seconds // 60, 60)
    return f"{h}h {m}m"


def profile_view(nav) -> ft.Control:
    """Read-only view of the current user. Editing lives in Settings."""
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    data = get_profile(user.id)
    rec = get_history(user.id, "week").records
    ts = trophy_summary(user.id)
    border = ft.Border.all(1, p.card_border) if p.card_border else None

    since = member_since(user.id)
    since_txt = datetime.strptime(since, "%Y-%m-%d").strftime("%b %d, %Y") if since else "-"

    def sz(x):
        return x * p.text_scale

    def card(title, controls):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=18,
            content=ft.Column(
                [ft.Text(title, size=sz(17), weight=ft.FontWeight.BOLD, color=p.text), *controls],
                spacing=10,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )

    def kv(label, value):
        return ft.Row(
            [
                ft.Text(label, size=sz(13), color=p.muted, expand=True),
                ft.Text(value, size=sz(13), weight=ft.FontWeight.W_700, color=p.text),
            ]
        )

    def pill(text):
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=5, horizontal=12),
            border_radius=ft.BorderRadius.all(14),
            bgcolor=ft.Colors.with_opacity(0.18, p.header_text),
            content=ft.Text(text, size=sz(12), weight=ft.FontWeight.W_700, color=p.header_text),
        )

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
            ft.Text("Profile", size=sz(26), weight=ft.FontWeight.W_800, color=p.header_text, expand=True),
            ft.IconButton(icon=ft.Icons.SETTINGS, icon_color=p.header_text, on_click=nav.settings),
        ]
    )
    identity = ft.Column(
        [
            ft.Container(content=avatar(user.name, data.avatar_color, 104), alignment=ft.Alignment.CENTER),
            ft.Text(user.name, size=sz(24), weight=ft.FontWeight.W_800, color=p.header_text, text_align=ft.TextAlign.CENTER),
            ft.Text(user.email, size=sz(13), color=p.header_text, text_align=ft.TextAlign.CENTER),
            ft.Row(
                [pill(user.role.title()), pill(f"Age {AGE_LABEL.get(user.age_band, user.age_band)}")],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=8,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        spacing=8,
    )
    details = card(
        "Details",
        [
            kv("Phone", data.phone or "-"),
            kv("Height", f"{data.height_cm} cm" if data.height_cm else "-"),
            kv("Weight", f"{data.weight_kg:g} kg" if data.weight_kg else "-"),
            kv("Member since", since_txt),
        ],
    )
    stats = card(
        "Training so far",
        [
            kv("Sessions", f"{rec.sessions:,}"),
            kv("Total reps", f"{rec.total_reps:,}"),
            kv("Total training time", _fmt_time(rec.seconds)),
            kv("Longest streak", f"{rec.longest_active} days"),
            kv("Trophy level", f"{ts.level}  \u00b7  {ts.points} pts  \u00b7  {ts.unlocked}/{ts.total}"),
        ],
    )
    edit_btn = ft.Button(
        content="Edit in settings",
        bgcolor=p.mip_color,
        color="#FFFFFF",
        height=p.button_height,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
        on_click=nav.settings,
    )
    body = ft.Column(
        [header, identity, details, stats, edit_btn, ft.Container(height=12)],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=14,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    if len(p.bg_colors) > 1:
        bg = {"gradient": ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=list(p.bg_colors))}
    else:
        bg = {"bgcolor": p.bg_colors[0]}
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(vertical=12, horizontal=20),
        content=ft.SafeArea(content=body, expand=True),
        **bg,
    )
