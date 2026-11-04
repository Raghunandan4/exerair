import flet as ft

from exerair.services.clinics import get_contact
from exerair.services.consult import RANGES, SCOPES, TOPICS, ConsultError, create_share
from exerair.ui.components.avatar import avatar
from exerair.ui.components.chips import MultiChips
from exerair.ui.components.tabs import SegTabs
from exerair.ui.theme.profiles import profile_for

DEFAULT_SCOPES = {"mip", "mep", "history"}
METHOD_LABEL = {"chat": "Start chat", "voice": "Start voice call", "video": "Start video call"}
METHOD_ICON = {"chat": ft.Icons.CHAT_BUBBLE, "voice": ft.Icons.PHONE, "video": ft.Icons.VIDEOCAM}


def share_view(nav, contact_id: str, method: str) -> ft.Control:
    user = nav.state.user
    p = profile_for(user.age_band, dark=nav.is_dark())
    contact = get_contact(contact_id)
    border = ft.Border.all(1, p.card_border) if p.card_border else None
    err_color = "#FF8A80" if nav.is_dark() else "#C62828"
    fill = "#252B45" if nav.is_dark() else "#F3F4F8"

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
                spacing=12,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            ),
        )

    chip_colors = dict(
        on_bg=p.mip_color,
        on_fg="#FFFFFF",
        off_bg=ft.Colors.with_opacity(0.12, p.text),
        off_fg=p.text,
    )

    # ---- topics ----
    topics = MultiChips(TOPICS, set(), **chip_colors)

    # ---- data scopes (permission style) ----
    selected = set(DEFAULT_SCOPES)
    switches = {}
    presets = None

    def preset_for(values):
        if not values:
            return "none"
        if len(values) == len(SCOPES):
            return "all"
        return "selected"

    def sync_preset():
        key = preset_for(selected)
        presets.value = key
        presets._paint()
        presets.control.update()

    def on_switch(key):
        def handler(e):
            if e.control.value:
                selected.add(key)
            else:
                selected.discard(key)
            sync_preset()
        return handler

    def on_preset(key):
        if key == "none":
            selected.clear()
        elif key == "all":
            selected.update(k for k, _, _ in SCOPES)
        else:
            return
        for k, sw in switches.items():
            sw.value = k in selected
        scope_col.update()

    scope_rows = []
    for key, label, sub in SCOPES:
        sw = ft.Switch(value=key in selected, on_change=on_switch(key))
        switches[key] = sw
        scope_rows.append(
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text(label, size=sz(14), weight=ft.FontWeight.W_600, color=p.text),
                            ft.Text(sub, size=sz(11), color=p.muted),
                        ],
                        spacing=0,
                        expand=True,
                    ),
                    sw,
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )
        )
    scope_col = ft.Column(scope_rows, spacing=6)
    presets = SegTabs(
        [("none", "None"), ("selected", "Selected"), ("all", "Everything")],
        preset_for(selected),
        on_preset,
        active_bg=p.mip_color,
        active_fg="#FFFFFF",
        inactive_fg=p.text,
        track_bg=ft.Colors.with_opacity(0.12, p.text),
    )

    # ---- range + note ----
    range_tabs = SegTabs(
        [(k, label.replace("Last ", "")) for k, label in RANGES],
        "30d",
        lambda k: None,
        active_bg=p.mip_color,
        active_fg="#FFFFFF",
        inactive_fg=p.text,
        track_bg=ft.Colors.with_opacity(0.12, p.text),
    )
    note = ft.TextField(
        label="Anything else they should know? (optional)",
        multiline=True,
        min_lines=2,
        max_lines=4,
        filled=True,
        fill_color=fill,
        color=p.text,
        label_style=ft.TextStyle(color=p.muted),
        border_radius=14,
        border_width=0,
    )
    error = ft.Text("", size=sz(13), color=err_color, visible=False)

    def submit(e):
        try:
            share = create_share(
                user.id, contact.id, method, topics.values, selected, range_tabs.value, note.value or ""
            )
        except ConsultError as ex:
            error.value = str(ex)
            error.visible = True
            error.update()
            return
        if method == "chat":
            nav.chat(contact.id, share.id)
        else:
            nav.call(contact.id, method, share.id)

    header = ft.Row(
        [
            ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=p.header_text, on_click=nav.consult),
            ft.Text("Share & connect", size=sz(24), weight=ft.FontWeight.W_800, color=p.header_text),
        ]
    )
    who = ft.Row(
        [
            avatar(contact.name, contact.color, 48),
            ft.Column(
                [
                    ft.Text(contact.name, size=sz(17), weight=ft.FontWeight.W_800, color=p.header_text),
                    ft.Text(f"{contact.role}  \u00b7  {method.title()}", size=sz(12), color=p.header_text),
                ],
                spacing=2,
            ),
        ],
        spacing=12,
    )
    body = ft.Column(
        [
            header,
            who,
            card("What do you want to talk about?", [topics.control]),
            card(
                "What can they see?",
                [
                    presets.control,
                    scope_col,
                    ft.Text("Only the items switched on are shared.", size=sz(11), color=p.muted),
                ],
            ),
            card("How far back?", [range_tabs.control]),
            card("Add a note", [note]),
            error,
            ft.Button(
                content=METHOD_LABEL[method],
                icon=METHOD_ICON[method],
                bgcolor=p.mip_color,
                color="#FFFFFF",
                height=p.button_height,
                style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=28)),
                on_click=submit,
            ),
            ft.Text(
                "You can stop sharing any time from Consult, under Active sharing. "
                "Demo: nothing leaves this device yet.",
                size=sz(11),
                color=p.header_text,
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Container(height=12),
        ],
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
