import flet as ft

from exerair.core import history as H
from exerair.services.history import get_history
from exerair.ui.components.bar_chart import GroupedBarChart
from exerair.ui.components.rounded_bar import RoundedBar
from exerair.ui.components.tabs import SegTabs
from exerair.ui.theme.profiles import profile_for

PERIODS = [("week", "Week"), ("month", "Month"), ("year", "Year"), ("all", "All time")]
SUBTITLE = {
    "week": "Last 7 days",
    "month": "Last 30 days",
    "year": "Last 12 months",
    "all": "Since you started",
}


def _fmt_time(seconds: int) -> str:
    h, m = divmod(seconds // 60, 60)
    return f"{h}h {m}m"


def _fmt_day(d) -> str:
    return d.strftime("%b %d, %Y") if d else "-"


def history_view(nav) -> ft.Control:
    page = nav.page
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    border = ft.Border.all(1, p.card_border) if p.card_border else None
    width = int(min(max((page.width or 390) - 40 - 36, 240), 560))
    tick = ft.Colors.with_opacity(0.55, p.text)

    def sz(x):
        return x * p.text_scale

    def card(controls, padding=18):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=padding,
            content=ft.Column(controls, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        )

    def title(text):
        return ft.Text(text, size=sz(17), weight=ft.FontWeight.BOLD, color=p.text)

    def stat(label, value):
        return ft.Container(
            expand=True,
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=14,
            content=ft.Column(
                [
                    ft.Text(value, size=sz(20), weight=ft.FontWeight.W_800, color=p.text),
                    ft.Text(label, size=sz(12), color=p.muted),
                ],
                spacing=2,
            ),
        )

    def dot(color, text):
        return ft.Row(
            [
                ft.Container(width=10, height=10, bgcolor=color, border_radius=ft.BorderRadius.all(5)),
                ft.Text(text, size=sz(11), color=p.muted),
            ],
            spacing=5,
        )

    def kv(label, value):
        return ft.Row(
            [
                ft.Text(label, size=sz(13), color=p.muted, expand=True),
                ft.Text(value, size=sz(13), weight=ft.FontWeight.W_700, color=p.text),
            ]
        )

    # ---- switchable chart + stats ----
    area = ft.Container()
    show = {"mip": True, "mep": True}
    current = {"period": "week"}
    toggles = {}

    def style_toggle(key):
        color = p.mip_color if key == "mip" else p.mep_color
        chip = toggles[key]
        on = show[key]
        chip.bgcolor = color if on else None
        chip.border = ft.Border.all(2, color)
        chip.content.color = "#FFFFFF" if on else color

    def toggle(key):
        other = "mep" if key == "mip" else "mip"
        if show[key] and not show[other]:
            nav.toast("Keep at least one series on")
            return
        show[key] = not show[key]
        style_toggle(key)
        toggles[key].update()
        render(current["period"])

    for key, label in (("mip", "Inhale (MIP)"), ("mep", "Exhale (MEP)")):
        toggles[key] = ft.Container(
            padding=ft.Padding.symmetric(vertical=8, horizontal=14),
            border_radius=ft.BorderRadius.all(20),
            content=ft.Text(label, size=sz(13), weight=ft.FontWeight.W_700),
            on_click=lambda e, k=key: toggle(k),
        )
        style_toggle(key)
    toggle_row = ft.Row(list(toggles.values()), spacing=8)

    def render(period: str, update: bool = True):
        current["period"] = period
        data = get_history(user.id, period)
        b = data.buckets
        sm, se = show["mip"], show["mep"]
        every = {"week": 1, "month": 5, "year": 1}.get(period, max(1, len(b) // 6))
        chart = GroupedBarChart(
            b,
            width=width,
            height=170,
            mip_color=p.mip_color,
            mep_color=p.mep_color,
            tick_color=tick,
            text_color=p.muted,
            label_every=every,
            show_mip=sm,
            show_mep=se,
        )
        span = sum(x.days for x in b)
        total = sum((x.mip if sm else 0) + (x.mep if se else 0) for x in b)
        if sm and se:
            hit, hit_label = sum(x.goal_days for x in b), "Days both rings closed"
        elif sm:
            hit, hit_label = sum(x.mip_days for x in b), "Days inhale goal hit"
        else:
            hit, hit_label = sum(x.mep_days for x in b), "Days exhale goal hit"

        bm = max([x.mip_peak for x in b] + [0])
        be = max([x.mep_peak for x in b] + [0])
        best_tiles = []
        if sm:
            best_tiles.append(stat("Best inhale", f"{bm:.0f} cmH\u2082O" if bm else "-"))
        if se:
            best_tiles.append(stat("Best exhale", f"{be:.0f} cmH\u2082O" if be else "-"))
        if len(best_tiles) == 1:
            best_tiles.append(stat("Avg reps / day", f"{total / span:.0f}" if span else "-"))

        legend_items = []
        if sm:
            legend_items.append(dot(p.mip_color, "Inhale"))
        if se:
            legend_items.append(dot(p.mep_color, "Exhale"))
        legend_items.append(
            ft.Row(
                [ft.Container(width=14, height=3, bgcolor=tick), ft.Text("Goal", size=sz(11), color=p.muted)],
                spacing=5,
            )
        )
        extra = []
        if data.records.sessions == 0:
            extra = [
                ft.Text(
                    "No sessions yet. Finish a training session to see your history here.",
                    size=sz(13),
                    color=p.muted,
                )
            ]
        chart_card = card(
            [
                title("Training volume"),
                ft.Text(f"Reps at target pressure \u00b7 {SUBTITLE[period]}", size=sz(12), color=p.muted),
                ft.Row(legend_items, spacing=14),
                chart.control,
                *extra,
            ]
        )
        stats = ft.Column(
            [
                ft.Row([stat("Total reps", f"{total:,}"), stat(hit_label, f"{hit} / {span}")], spacing=12),
                ft.Row(best_tiles, spacing=12),
            ],
            spacing=12,
        )
        area.content = ft.Column([chart_card, stats], spacing=14)
        if update:
            area.update()
        page.run_task(chart.grow)

    render("week", update=False)

    # ---- static cards: goals + records ----
    base = get_history(user.id, "week")
    rec = base.records

    def goal_bar(color, value, goal):
        bar = RoundedBar(page, min(1.0, value / goal), color, ft.Colors.with_opacity(0.18, color), height=14)
        return ft.Column(
            [
                ft.Row(
                    [
                        ft.Text("", expand=True),
                        ft.Text(f"{value} / {goal} days", size=sz(12), color=p.muted),
                    ]
                ),
                bar.control,
            ],
            spacing=4,
        )

    month_goal = goal_bar(p.mip_color, base.month_days, H.MONTHLY_GOAL_DAYS)
    year_goal = goal_bar(p.mep_color, base.year_days, H.YEARLY_GOAL_DAYS)
    goals_card = card(
        [
            title("Goals"),
            ft.Text("This month: close both rings", size=sz(13), weight=ft.FontWeight.W_600, color=p.text),
            month_goal,
            ft.Text("This year: close both rings", size=sz(13), weight=ft.FontWeight.W_600, color=p.text),
            year_goal,
        ]
    )

    records_card = card(
        [
            title("All-time records"),
            kv("Best inhale peak", f"{rec.best_mip:.0f} cmH\u2082O  \u00b7  {_fmt_day(rec.best_mip_day)}" if rec.best_mip else "-"),
            kv("Best exhale peak", f"{rec.best_mep:.0f} cmH\u2082O  \u00b7  {_fmt_day(rec.best_mep_day)}" if rec.best_mep else "-"),
            kv("Most reps in a day", f"{rec.best_day_reps}  \u00b7  {_fmt_day(rec.best_day)}" if rec.best_day_reps else "-"),
            kv("Longest training streak", f"{rec.longest_active} days"),
            kv("Longest double-ring streak", f"{rec.longest_rings} days"),
            kv("Total sessions", f"{rec.sessions:,}"),
            kv("Total reps", f"{rec.total_reps:,}"),
            kv("Total training time", _fmt_time(rec.seconds)),
        ]
    )

    trophies_tile = ft.Container(
        bgcolor=p.card_bg,
        border=border,
        border_radius=ft.BorderRadius.all(p.radius),
        padding=16,
        on_click=nav.trophies,
        content=ft.Row(
            [
                ft.Icon(ft.Icons.EMOJI_EVENTS, color="#E0A100", size=sz(30)),
                ft.Text("View trophies", size=sz(15), weight=ft.FontWeight.W_700, color=p.text, expand=True),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, color=p.muted),
            ],
            spacing=12,
        ),
    )

    tabs = SegTabs(
        PERIODS,
        "week",
        lambda k: render(k),
        active_bg=p.mip_color,
        active_fg="#FFFFFF",
        inactive_fg=p.header_text,
        track_bg=ft.Colors.with_opacity(0.15, p.header_text),
    )

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
            ft.Text("History", size=sz(26), weight=ft.FontWeight.W_800, color=p.header_text, expand=True),
            ft.IconButton(icon=ft.Icons.EMOJI_EVENTS, icon_color=p.header_text, on_click=nav.trophies),
        ]
    )

    body = ft.Column(
        [header, tabs.control, toggle_row, area, goals_card, records_card, trophies_tile, ft.Container(height=12)],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=14,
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
