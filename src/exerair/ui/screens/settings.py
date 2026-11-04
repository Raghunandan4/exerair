import flet as ft

from exerair.services.auth import AuthError
from exerair.services.profile import (
    AVATAR_COLORS,
    change_email,
    change_password,
    get_profile,
    set_theme_mode,
    update_profile,
)
from exerair.ui.components.avatar import avatar
from exerair.ui.components.inputs import ChoiceChips
from exerair.ui.components.tabs import SegTabs
from exerair.ui.theme import tokens as t
from exerair.ui.theme.profiles import profile_for


def settings_view(nav) -> ft.Control:
    user = nav.state.user
    data = get_profile(user.id)
    p = profile_for(user.age_band, dark=nav.is_dark())
    dark = nav.is_dark()
    err_color = "#FF8A80" if dark else "#C62828"
    fill = "#252B45" if dark else ("#F3EEFF" if p.key == "child" else "#FFFFFF")
    border = ft.Border.all(1, p.card_border) if p.card_border else None

    def sz(x):
        return x * p.text_scale

    def field(label, value="", password=False):
        return ft.TextField(
            label=label,
            value="" if value is None else str(value),
            password=password,
            can_reveal_password=password,
            filled=True,
            fill_color=fill,
            color=p.text,
            label_style=ft.TextStyle(color=p.muted),
            border_radius=14,
            border_width=0,
        )

    def msg():
        return ft.Text("", size=sz(13), color=err_color, visible=False)

    def fail(ctl, text):
        ctl.value = text
        ctl.visible = True
        ctl.update()

    def card(title, controls):
        return ft.Container(
            bgcolor=p.card_bg,
            border=border,
            border_radius=ft.BorderRadius.all(p.radius),
            padding=18,
            content=ft.Column(
                [ft.Text(title, size=sz(17), weight=ft.FontWeight.BOLD, color=p.text), *controls],
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )

    def action(label, on_click, color=None):
        return ft.Button(
            content=label,
            bgcolor=color or p.mip_color,
            color="#FFFFFF",
            height=p.button_height,
            style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
            on_click=on_click,
        )

    # ---- avatar + color swatches ----
    chosen = {"color": data.avatar_color}
    av = avatar(user.name, chosen["color"], 96)
    swatches = {}

    def paint_swatches():
        for c, box in swatches.items():
            box.border = ft.Border.all(3, p.text if c == chosen["color"] else "#00000000")

    def pick(c):
        chosen["color"] = c
        av.bgcolor = c
        paint_swatches()
        av.update()
        swatch_row.update()

    for c in AVATAR_COLORS:
        swatches[c] = ft.Container(
            width=34,
            height=34,
            bgcolor=c,
            border_radius=ft.BorderRadius.all(17),
            on_click=lambda e, col=c: pick(col),
        )
    paint_swatches()
    swatch_row = ft.Row(
        list(swatches.values()), alignment=ft.MainAxisAlignment.CENTER, wrap=True, spacing=8
    )

    # ---- details card ----
    name = field("Full name", user.name)
    phone = field("Phone (optional)", data.phone)
    height = field("Height in cm (optional)", data.height_cm)
    weight = field("Weight in kg (optional)", data.weight_kg)
    age = ChoiceChips(
        [("child", "Under 13"), ("adult", "13 - 64"), ("senior", "65+")],
        value=user.age_band,
        on_bg=p.mip_color,
        on_fg="#FFFFFF",
        off_bg=ft.Colors.with_opacity(0.15, p.text),
        off_fg=p.text,
    )
    m1 = msg()

    def save_details(e):
        try:
            nav.state.user = update_profile(
                user.id,
                name=name.value,
                age_band=age.value,
                phone=phone.value,
                height_cm=height.value,
                weight_kg=weight.value,
                avatar_color=chosen["color"],
            )
        except AuthError as ex:
            return fail(m1, str(ex))
        nav.settings()
        nav.toast("Profile saved")

    # ---- email card ----
    new_email = field("New email")
    email_pw = field("Current password", password=True)
    m2 = msg()

    def save_email(e):
        try:
            nav.state.user = change_email(user.id, email_pw.value, new_email.value)
        except AuthError as ex:
            return fail(m2, str(ex))
        nav.settings()
        nav.toast("Email updated")

    # ---- password card ----
    cur_pw = field("Current password", password=True)
    new_pw = field("New password (8+ characters)", password=True)
    new_pw2 = field("Confirm new password", password=True)
    m3 = msg()

    def save_password(e):
        if (new_pw.value or "") != (new_pw2.value or ""):
            return fail(m3, "New passwords do not match.")
        try:
            change_password(user.id, cur_pw.value, new_pw.value)
        except AuthError as ex:
            return fail(m3, str(ex))
        nav.settings()
        nav.toast("Password updated")

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.home),
            ft.Text("Settings", size=sz(26), weight=ft.FontWeight.W_800, color=p.header_text),
        ]
    )
    def on_theme(mode):
        set_theme_mode(user.id, mode)
        nav.state.theme_mode = mode
        nav.apply_theme()
        nav.settings()

    theme_tabs = SegTabs(
        [("system", "System"), ("light", "Light"), ("dark", "Dark")],
        nav.state.theme_mode,
        on_theme,
        active_bg=p.mip_color,
        active_fg="#FFFFFF",
        inactive_fg=p.text,
        track_bg=ft.Colors.with_opacity(0.12, p.text),
    )
    appearance_card = card(
        "Appearance",
        [
            ft.Text("System follows your phone's light or dark setting.", size=sz(12), color=p.muted),
            theme_tabs.control,
        ],
    )

    identity = ft.Column(
        [
            ft.Container(content=av, alignment=ft.Alignment.CENTER),
            swatch_row,
            ft.Text(
                f"{user.email}  \u00b7  {user.role}",
                size=sz(13),
                color=p.header_text,
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        spacing=10,
    )

    body = ft.Column(
        [
            header,
            identity,
            appearance_card,
            card(
                "Your details",
                [
                    name,
                    ft.Text("Age group", size=sz(13), color=p.muted),
                    age.control,
                    phone,
                    height,
                    weight,
                    m1,
                    action("Save changes", save_details),
                ],
            ),
            card("Change email", [new_email, email_pw, m2, action("Update email", save_email, p.mep_color)]),
            card(
                "Change password",
                [cur_pw, new_pw, new_pw2, m3, action("Update password", save_password, p.mep_color)],
            ),
            ft.Button(
                content="Log out",
                bgcolor=t.MAROON,
                color="#FFFFFF",
                height=p.button_height,
                style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
                on_click=nav.logout,
            ),
            ft.Container(height=12),
        ],
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=16,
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
