import flet as ft

from exerair.core.trophies import TIER_ORDER, UNITS
from exerair.ui.components.rounded_bar import RoundedBar

# (gradient start, gradient end, icon color)
TIER_STYLE = {
    "bronze": ("#E0A370", "#A9622A", "#FFFFFF"),
    "silver": ("#F5F5F5", "#9AA0A6", "#4A4F55"),
    "gold": ("#FFE27A", "#E0A100", "#7A5200"),
    "platinum": ("#F4FAFF", "#8FB4FF", "#3B4F7A"),
}


def trophy_badge(tier: str, size: int = 48, unlocked: bool = True) -> ft.Container:
    c1, c2, icon = TIER_STYLE[tier]
    if not unlocked:
        return ft.Container(
            width=size,
            height=size,
            bgcolor="#8A8F98",
            border_radius=ft.BorderRadius.all(size / 2),
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.LOCK, size=size * 0.5, color="#FFFFFF"),
        )
    return ft.Container(
        width=size,
        height=size,
        border_radius=ft.BorderRadius.all(size / 2),
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_LEFT, end=ft.Alignment.BOTTOM_RIGHT, colors=[c1, c2]),
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(ft.Icons.EMOJI_EVENTS, size=size * 0.55, color=icon),
    )


def progress_text(state) -> str:
    t = state.trophy
    if t.metric == "all":
        return f"{int(state.value)} trophies unlocked"
    return f"{int(state.value)} / {t.target} {UNITS[t.metric]}"


def trophy_highlight(page, p, summary, on_click) -> ft.Control:
    def sz(x):
        return x * p.text_scale

    border = ft.Border.all(1, p.card_border) if p.card_border else None
    rows = []

    if summary.latest:
        L = summary.latest
        rows.append(
            ft.Row(
                [
                    trophy_badge(L.trophy.tier, 64),
                    ft.Column(
                        [
                            ft.Text("LATEST TROPHY", size=sz(11), color=p.muted, weight=ft.FontWeight.W_700),
                            ft.Text(L.trophy.name, size=sz(18), weight=ft.FontWeight.W_800, color=p.text),
                            ft.Text(
                                f"{L.trophy.tier.title()}  \u00b7  {L.unlocked_on.strftime('%b %d, %Y')}",
                                size=sz(12),
                                color=p.muted,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Column(
                        [
                            ft.Text(f"{summary.unlocked}/{summary.total}", size=sz(16), weight=ft.FontWeight.BOLD, color=p.text),
                            ft.Text(f"{summary.points} pts", size=sz(12), color=p.muted),
                        ],
                        spacing=0,
                        horizontal_alignment=ft.CrossAxisAlignment.END,
                    ),
                ],
                spacing=14,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
    else:
        rows.append(
            ft.Row(
                [
                    trophy_badge("bronze", 56, unlocked=False),
                    ft.Column(
                        [
                            ft.Text("Trophies", size=sz(18), weight=ft.FontWeight.W_800, color=p.text),
                            ft.Text("Finish a session to earn First Breath.", size=sz(12), color=p.muted),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=14,
            )
        )

    if summary.next_up:
        N = summary.next_up
        bar = RoundedBar(page, N.progress, p.mip_color, ft.Colors.with_opacity(0.18, p.mip_color), height=10)
        rows.append(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(f"Next: {N.trophy.name}", size=sz(13), weight=ft.FontWeight.W_600, color=p.text, expand=True),
                            ft.Text(progress_text(N), size=sz(12), color=p.muted),
                        ]
                    ),
                    bar.control,
                ],
                spacing=6,
            )
        )

    counts = ft.Row(
        [
            ft.Row(
                [trophy_badge(t, 26), ft.Text(str(summary.counts[t]), size=sz(14), weight=ft.FontWeight.BOLD, color=p.text)],
                spacing=6,
            )
            for t in TIER_ORDER
        ],
        alignment=ft.MainAxisAlignment.SPACE_AROUND,
    )
    rows.append(counts)

    return ft.Container(
        bgcolor=p.card_bg,
        border=border,
        border_radius=ft.BorderRadius.all(p.radius),
        padding=18,
        on_click=on_click,
        content=ft.Column(rows, spacing=14, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
    )


def announce_trophies(nav, newly: list) -> None:
    top = sorted(newly, key=lambda s: TIER_ORDER.index(s.trophy.tier))[0]
    extra = len(newly) - 1
    text = f"Trophy unlocked: {top.trophy.name}" + (f"  (+{extra} more)" if extra else "")
    nav.page.show_dialog(
        ft.SnackBar(
            bgcolor="#0B0D14",
            content=ft.Row(
                [trophy_badge(top.trophy.tier, 32), ft.Text(text, color="#FFFFFF", expand=True)],
                spacing=10,
            ),
        )
    )
