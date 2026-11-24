import flet as ft

from exerair.core.game import ATTEMPT_SECONDS, TIERS, TRIES
from exerair.services.game import best_score

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
DIM = "#C9A0A0"
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
SKYLINE = [max(6, h * 2 // 3) for h in (
    10, 24, 16, 38, 20, 30, 12, 44, 18, 26, 34, 14, 40, 22, 28, 12,
    36, 20, 30, 16, 42, 24, 14, 32, 18, 38, 22, 28, 12, 34, 20, 40,
)]


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def menu_view(nav, mode: str) -> ft.Control:
    user = nav.state.user
    label, short, accent = MODE[mode]
    other = "mep" if mode == "mip" else "mip"
    tier = nav.state.tier
    other_tier = "T2" if tier == "T1" else "T1"
    best = best_score(user.id, mode, tier)
    state = {"howto": False}

    # ---------- left side: title or guide ----------
    def title_block():
        shadow = ft.Container(left=4, top=4, width=360, content=mono("BREATH BLASTER", 38, "#7A0A12", text_align=ft.TextAlign.CENTER))
        main = ft.Container(left=0, top=0, width=360, content=mono("BREATH BLASTER", 38, AMBER, text_align=ft.TextAlign.CENTER))
        return ft.Column(
            [
                ft.Container(width=360, height=56, content=ft.Stack([shadow, main])),
                mono("A BREATH-POWERED SHOOTER  .  DEMO", 11, DIM, text_align=ft.TextAlign.CENTER),
                ft.Row(
                    [
                        ft.Icon(ft.Icons.WHATSHOT, color="#FF5E3A", size=30),
                        ft.Icon(ft.Icons.SPORTS_ESPORTS, color=AMBER, size=30),
                        ft.Icon(ft.Icons.WHATSHOT, color="#FF5E3A", size=30),
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=16,
                ),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=14,
            expand=True,
        )

    def howto_block():
        steps = [
            "1  A TARGET IN cmH2O SHOWS ON THE METER. REACH IT BEFORE THE TIMER ENDS.",
            "2  REACHED IT? PRESS UP (D-PAD OR ARROW UP) TO FIRE. THE ROW ROTATES RIGHT TO THE NEXT TARGET.",
            f"3  COULD NOT REACH IT? PRESS RIGHT. YOU GET {TRIES} TRIES, THEN RELAX AND PRESS LEFT FOR ONE BONUS TRY.",
            "4  FAILED THE BONUS TRY TOO? YOU STEP BACK ONE TARGET. HIT IT AGAIN TO PROVE IT, THEN GET ONE LAST TRY AT THE TARGET YOU MISSED.",
            "5  MISS THAT LAST TRY AND THE MONSTER EATS YOU. THE RESULT SHOWS YOUR ESTIMATED MAX, HALFWAY BETWEEN YOUR BEST HIT AND THE MISS.",
            "6  AFTER LEVEL 1 (T1) YOU CAN SHIFT TO LEVEL 2 (T2) OR FINISH.",
        ]
        return ft.Container(
            bgcolor="#1A0A0C",
            border=ft.Border.all(2, accent),
            border_radius=ft.BorderRadius.all(4),
            padding=14,
            expand=True,
            content=ft.Column(
                [mono("HOW TO PLAY", 15, AMBER), *[mono(s, 11) for s in steps]],
                spacing=8,
                scroll=ft.ScrollMode.AUTO,
            ),
        )

    left = ft.Container(expand=5, content=title_block())
    howto_label = mono("HOW TO PLAY", 13)

    def toggle_howto(e):
        state["howto"] = not state["howto"]
        left.content = howto_block() if state["howto"] else title_block()
        howto_label.value = "CLOSE GUIDE" if state["howto"] else "HOW TO PLAY"
        left.update()
        howto_label.update()

    def switch_tier(e):
        nav.state.tier = other_tier
        nav.game_menu(mode)

    # ---------- right side: buttons ----------
    def button(content, on_click, primary=False):
        return ft.Container(
            bgcolor=AMBER if primary else "#1A0A0C",
            border=ft.Border.all(3, "#7A5200" if primary else accent),
            padding=ft.Padding.symmetric(vertical=8, horizontal=14),
            on_click=on_click,
            content=content,
        )

    info = ft.Container(
        bgcolor="#1A0A0C",
        border=ft.Border.all(2, accent),
        border_radius=ft.BorderRadius.all(4),
        padding=10,
        content=ft.Column(
            [
                mono(f"MODE    {label} ({short})", 12, accent),
                mono(f"TIER    {tier}: " + " ".join(str(t) for t in TIERS[tier]), 11),
                mono(f"RULES   {TRIES} TRIES . {ATTEMPT_SECONDS:.0f}S EACH", 11),
                mono(f"BEST    {best if best is not None else '-'}", 11, AMBER),
            ],
            spacing=3,
        ),
    )
    menu = ft.Column(
        [
            info,
            button(mono("START TRAINING", 17, "#1A0A0C"), lambda e: nav.game_countdown(mode), primary=True),
            button(howto_label, toggle_howto),
            button(mono(f"LEVEL TIER: {tier}  (TAP FOR {other_tier})", 12), switch_tier),
            button(mono(f"SWITCH TO {'EXHALE' if mode == 'mip' else 'INHALE'}", 12), lambda e: nav.game_menu(other)),
        ],
        spacing=8,
        expand=4,
        scroll=ft.ScrollMode.AUTO,
        alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    # ---------- top bar + skyline ----------
    top = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color="#FFFFFF", on_click=nav.home),
            mono("EXERAIR", 12, DIM),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    skyline = ft.Row(
        [ft.Container(expand=True, height=h, bgcolor="#3A0A10") for h in SKYLINE],
        spacing=2,
        vertical_alignment=ft.CrossAxisAlignment.END,
    )
    body = ft.Column(
        [
            top,
            ft.Row([left, menu], expand=True, spacing=24, vertical_alignment=ft.CrossAxisAlignment.CENTER),
            skyline,
        ],
        expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER, colors=BG),
        padding=ft.Padding.symmetric(vertical=6, horizontal=16),
        content=ft.SafeArea(content=body, expand=True),
    )
