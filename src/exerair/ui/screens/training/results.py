import asyncio

import flet as ft

from exerair.services.game import top_scores

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
DIM = "#C9A0A0"
EDGE = "#6B5A2B"
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
MEDALS = ["#FFD700", "#C0C0C0", "#CD7F32"]

# landscape height budget (logical px); must fit the shortest common landscape iPhone
MIN_SCREEN_H = 320
PAD_V = 6
GAP = 10
TITLE_H = 34
BADGE_H = 22
STATS_H = 128
BUTTON_H = 44
TOP_LABEL_H = 16
CARD_H = 56
CARDS = 3


def needed_height() -> int:
    left = TITLE_H + BADGE_H + STATS_H + 2 * GAP
    right = TOP_LABEL_H + CARDS * CARD_H + CARDS * GAP
    return max(left, right) + GAP + BUTTON_H + 2 * PAD_V


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def results_view(nav, mode: str, summary: dict, result: dict) -> ft.Control:
    """Landscape: how the run ended, then the top scores drop in like highlights."""
    page = nav.page
    user = nav.state.user
    label, short, accent = MODE[mode]
    won = summary["won"]
    top = top_scores(user.id, mode, summary["tier"], CARDS)
    alive = {"v": True}

    if not won:
        headline = "YOU WERE EATEN"
    elif summary.get("cleared_all"):
        headline = "YOU WIN!"
    else:
        headline = "TRAINING COMPLETE"
    title = mono(headline, 26, "#7CFFB2" if won else "#FF8A80")
    est = summary.get("estimate")
    est_text = f"~{est:g} cmH2O" if est is not None else f">= {summary['best']} cmH2O"
    badge = ft.Container(
        visible=result["rank"] == 1,
        height=BADGE_H,
        padding=ft.Padding.symmetric(vertical=3, horizontal=10),
        bgcolor=AMBER,
        content=mono("NEW HIGH SCORE!", 12, "#1A0A0C"),
    )

    def kv(k, v):
        return ft.Row([mono(k, 12, DIM, expand=True), mono(v, 13)])

    stats = ft.Container(
        padding=10,
        bgcolor="#1A0A0C",
        border=ft.Border.all(2, accent),
        border_radius=ft.BorderRadius.all(4),
        content=ft.Column(
            [
                kv("SCORE", str(summary["score"])),
                kv("HITS", str(summary["hits"])),
                kv("BEST HIT", f"{summary['best']} cmH2O"),
                kv("EST. MAX", est_text),
                kv("TIME", f"{summary['seconds']}s"),
            ],
            spacing=3,
        ),
    )
    left = ft.Column([title, ft.Row([badge]), stats], spacing=GAP, expand=5)

    def card(i, row):
        mine = row["id"] == result["id"]
        return ft.Container(
            height=CARD_H,
            offset=ft.Offset(0, -4),
            opacity=0,
            animate_offset=ft.Animation(800, ft.AnimationCurve.BOUNCE_OUT),
            animate_opacity=ft.Animation(250, ft.AnimationCurve.LINEAR),
            padding=ft.Padding.symmetric(vertical=6, horizontal=10),
            bgcolor="#1A0A0C",
            border=ft.Border.all(2, AMBER if mine else EDGE),
            border_radius=ft.BorderRadius.all(4),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.EMOJI_EVENTS, color=MEDALS[i], size=28),
                    ft.Column(
                        [
                            mono(f"{row['score']}" + ("   < THIS RUN" if mine else ""), 16, AMBER if mine else "#FFFFFF"),
                            mono(
                                f"{row['tier']} . {row['kills']} kills . best {row['best']:.0f} cmH2O",
                                10,
                                DIM,
                            ),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    cards = [card(i, row) for i, row in enumerate(top)]
    right = ft.Column(
        [mono(f"TOP SCORES  .  {label}  .  {summary['tier']}", 11, DIM), *cards],
        spacing=GAP,
        expand=4,
    )

    async def drop():
        try:
            await asyncio.sleep(0.5)
            for c in cards:
                if not alive["v"]:
                    return
                c.offset = ft.Offset(0, 0)
                c.opacity = 1
                c.update()
                await asyncio.sleep(0.4)
        except Exception:
            return

    page.run_task(drop)

    def go_menu(e=None):
        alive["v"] = False
        nav.game_menu(mode)

    menu_btn = ft.Container(
        height=BUTTON_H,
        bgcolor=AMBER,
        border=ft.Border.all(3, "#7A5200"),
        alignment=ft.Alignment.CENTER,
        on_click=go_menu,
        content=mono("GAME MENU", 18, "#1A0A0C"),
    )
    body = ft.Column(
        [
            ft.Row([left, right], expand=True, spacing=20, vertical_alignment=ft.CrossAxisAlignment.START),
            menu_btn,
        ],
        expand=True,
        spacing=GAP,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=PAD_V, horizontal=16),
        content=ft.SafeArea(content=body, expand=True),
    )
