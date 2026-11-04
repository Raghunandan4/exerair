import flet as ft

from exerair.services.history import target_cmh2o

BG = ["#0D0204", "#2A0508"]
MONO = "monospace"
AMBER = "#FFC627"
DIM = "#C9A0A0"
MODE = {"mip": ("INHALE", "MIP", "#FF5E3A"), "mep": ("EXHALE", "MEP", "#27E0FF")}
SKYLINE = [10, 24, 16, 38, 20, 30, 12, 44, 18, 26, 34, 14, 40, 22, 28, 12, 36, 20, 30, 16,
           42, 24, 14, 32, 18, 38, 22, 28, 12, 34, 20, 40]


def mono(text, size=14, color="#FFFFFF", weight=ft.FontWeight.BOLD, **kw):
    return ft.Text(text, size=size, color=color, weight=weight, font_family=MONO, **kw)


def menu_view(nav, mode: str) -> ft.Control:
    user = nav.state.user
    label, short, accent = MODE[mode]
    other = "mep" if mode == "mip" else "mip"
    target = target_cmh2o(user, mode)
    state = {"howto": False}
    verb = "in" if mode == "mip" else "out"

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
            f"1  WATCH THE METER. IT SHOWS YOUR LIVE PRESSURE IN cmH2O.",
            f"2  BREATHE {verb.upper()} UNTIL YOU HIT THE TARGET MARK. THAT IS D-PAD UP, AND IT FIRES.",
            "3  EVERY SHOT USES AMMO. WHEN AMMO RUNS LOW YOU SEE A RELAX CUE.",
            "4  TAKE A SLOW, RELAXED BREATH AND YOUR AMMO FILLS UP AGAIN.",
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
    howto_label = mono("HOW TO PLAY", 15)

    def toggle_howto(e):
        state["howto"] = not state["howto"]
        left.content = howto_block() if state["howto"] else title_block()
        howto_label.value = "CLOSE GUIDE" if state["howto"] else "HOW TO PLAY"
        left.update()
        howto_label.update()

    # ---------- right side: buttons ----------
    def button(content, on_click, primary=False):
        return ft.Container(
            bgcolor=AMBER if primary else "#1A0A0C",
            border=ft.Border.all(3, "#7A5200" if primary else accent),
            padding=ft.Padding.symmetric(vertical=11, horizontal=16),
            on_click=on_click,
            content=content,
        )

    target_line = f"TARGET  ~{target} cmH2O" if target else "TARGET  SET AFTER FIRST SESSION"
    info = ft.Container(
        bgcolor="#1A0A0C",
        border=ft.Border.all(2, accent),
        border_radius=ft.BorderRadius.all(4),
        padding=10,
        content=ft.Column([mono(f"MODE    {label} ({short})", 12, accent), mono(target_line, 12)], spacing=4),
    )
    menu = ft.Column(
        [
            info,
            button(mono("START TRAINING", 17, "#1A0A0C"), lambda e: nav.game_countdown(mode), primary=True),
            button(howto_label, toggle_howto),
            button(mono(f"SWITCH TO {'EXHALE' if mode == 'mip' else 'INHALE'}", 13), lambda e: nav.game_menu(other)),
        ],
        spacing=10,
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
