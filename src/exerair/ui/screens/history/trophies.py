import flet as ft

from exerair.core.trophies import TIER_ORDER, TIER_POINTS, summarize
from exerair.services.history import trophy_states
from exerair.ui.components.rounded_bar import RoundedBar
from exerair.ui.components.trophy import TIER_STYLE, progress_text, trophy_badge
from exerair.ui.theme.profiles import profile_for


def trophies_view(nav) -> ft.Control:
    page = nav.page
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    border = ft.Border.all(1, p.card_border) if p.card_border else None
    states = trophy_states(user.id)
    s = summarize(states)

    def sz(x):
        return x * p.text_scale

    def card(controls):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=18,
            content=ft.Column(controls, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )

    pct = int(100 * s.unlocked / s.total)
    level_bar = RoundedBar(
        page, (s.points % 100) / 100, p.mip_color, ft.Colors.with_opacity(0.18, p.mip_color), height=10
    )
    summary_card = card(
        [
            ft.Row(
                [
                    ft.Container(
                        width=76,
                        height=76,
                        bgcolor=p.mip_color,
                        border_radius=ft.BorderRadius.all(38),
                        alignment=ft.Alignment.CENTER,
                        content=ft.Text(str(s.level), size=sz(32), weight=ft.FontWeight.W_800, color="#FFFFFF"),
                    ),
                    ft.Column(
                        [
                            ft.Text("TROPHY LEVEL", size=sz(11), color=p.muted, weight=ft.FontWeight.W_700),
                            ft.Text(f"{s.points} points", size=sz(22), weight=ft.FontWeight.W_800, color=p.text),
                            level_bar.control,
                        ],
                        spacing=4,
                        expand=True,
                    ),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            ft.Text(f"{s.unlocked} of {s.total} trophies  \u00b7  {pct}%", size=sz(13), color=p.muted),
            ft.Row(
                [
                    ft.Row(
                        [
                            trophy_badge(t, 30),
                            ft.Text(str(s.counts[t]), size=sz(15), weight=ft.FontWeight.BOLD, color=p.text),
                        ],
                        spacing=6,
                    )
                    for t in TIER_ORDER
                ],
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
            ),
        ]
    )

    def trophy_row(st):
        t = st.trophy
        got = st.unlocked_on is not None
        tier_color = TIER_STYLE[t.tier][1]
        if got:
            status = ft.Text(
                f"Unlocked {st.unlocked_on.strftime('%b %d, %Y')}  \u00b7  +{TIER_POINTS[t.tier]} pts",
                size=sz(12),
                color=p.muted,
            )
        else:
            bar = RoundedBar(page, st.progress, tier_color, ft.Colors.with_opacity(0.2, tier_color), height=8)
            status = ft.Column([bar.control, ft.Text(progress_text(st), size=sz(11), color=p.muted)], spacing=4)
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=14,
            opacity=1.0 if got else 0.75,
            content=ft.Row(
                [
                    trophy_badge(t.tier, 52, unlocked=got),
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(t.name, size=sz(15), weight=ft.FontWeight.W_800, color=p.text, expand=True),
                                    ft.Text(t.tier.title(), size=sz(11), weight=ft.FontWeight.W_700, color=tier_color),
                                ]
                            ),
                            ft.Text(t.desc, size=sz(12), color=p.muted),
                            status,
                        ],
                        spacing=4,
                        expand=True,
                    ),
                ],
                spacing=14,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    unlocked = sorted((x for x in states if x.unlocked_on), key=lambda x: x.unlocked_on, reverse=True)
    locked = sorted((x for x in states if not x.unlocked_on), key=lambda x: x.progress, reverse=True)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
            ft.Text("Trophies", size=sz(26), weight=ft.FontWeight.W_800, color=p.header_text),
        ]
    )
    body = ft.Column(
        [header, summary_card, *[trophy_row(x) for x in unlocked + locked], ft.Container(height=12)],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=12,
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
