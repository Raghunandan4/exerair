import flet as ft

from exerair.services import auth, clinic
from exerair.ui.theme import tokens as t


def _option(title, subtitle, icon, on_click):
    return ft.Container(
        padding=18,
        bgcolor=ft.Colors.with_opacity(0.06, t.TEXT),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.25, t.TEXT)),
        border_radius=ft.BorderRadius.all(16),
        on_click=on_click,
        content=ft.Row(
            [
                ft.Icon(icon, size=34, color=t.MAROON),
                ft.Column(
                    [
                        ft.Text(title, size=18, weight=ft.FontWeight.BOLD, color=t.TEXT),
                        ft.Text(subtitle, size=12, color=t.TEXT, opacity=0.75),
                    ],
                    spacing=3, expand=True,
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, color=t.TEXT),
            ],
            spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def account_type_view(nav):
    """Step 1 of signup: who is creating the account?"""
    body = ft.Column(
        [
            ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=t.TEXT, on_click=nav.welcome)]),
            ft.Text("Create account", size=28, weight=ft.FontWeight.BOLD, color=t.MAROON),
            ft.Text("I am a...", size=16, color=t.TEXT),
            _option("Patient / Trainer", "Train your breathing, play the game, track progress.", ft.Icons.AIR, nav.patient_signup),
            _option("Doctor / Clinician", "Follow patients who give you permission, watch live training, review results.", ft.Icons.MEDICAL_SERVICES, nav.clinician_signup),
        ],
        spacing=16, scroll=ft.ScrollMode.AUTO, expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True, bgcolor=t.BG, padding=ft.Padding.symmetric(vertical=16, horizontal=24),
        content=ft.SafeArea(content=body, expand=True),
    )


def _field(label, **kw):
    return ft.TextField(
        label=label, color=t.TEXT, border_color=ft.Colors.with_opacity(0.4, t.TEXT),
        focused_border_color=t.MAROON, label_style=ft.TextStyle(color=t.TEXT), **kw,
    )


def clinician_signup_view(nav):
    """Step 2 for clinicians: a short form, then straight to the clinic dashboard."""
    name = _field("Your full name")
    clinic_name = _field("Clinic or practice name")
    email = _field("Email", keyboard_type=ft.KeyboardType.EMAIL)
    password = _field("Password", password=True, can_reveal_password=True)
    confirm = _field("Confirm password", password=True, can_reveal_password=True)
    msg = ft.Text("", color="#D64545", size=13)

    def submit(e):
        try:
            if not (name.value or "").strip():
                raise ValueError("Enter your name")
            if not (clinic_name.value or "").strip():
                raise ValueError("Enter your clinic or practice name")
            if password.value != confirm.value:
                raise ValueError("The two passwords don't match")
            auth.create_user(email.value.strip(), name.value.strip(), password.value)
            user = auth.authenticate(email.value.strip(), password.value)
            clinic.register_clinician(user.id, clinic_name.value)
            nav.state.user = user
            nav.home()
        except Exception as ex:
            msg.value = str(ex)
            nav.page.update()

    def seg(label, active, on_click=None):
        return ft.Container(
            expand=True, alignment=ft.Alignment.CENTER,
            padding=ft.Padding.symmetric(vertical=10, horizontal=12),
            border_radius=ft.BorderRadius.all(12),
            bgcolor=t.MAROON if active else ft.Colors.with_opacity(0.08, t.TEXT),
            on_click=on_click,
            content=ft.Text(label, weight=ft.FontWeight.BOLD, color=t.WHITE if active else t.TEXT),
        )

    body = ft.Column(
        [
            ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, icon_color=t.TEXT, on_click=nav.signup)]),
            ft.Text("Clinician account", size=28, weight=ft.FontWeight.BOLD, color=t.MAROON),
            ft.Row([seg("Patient / Trainer", False, nav.patient_signup), seg("Doctor / Clinician", True)], spacing=8),
            name, clinic_name, email, password, confirm, msg,
            ft.Button(content="Create clinician account", bgcolor=t.MAROON, color=t.WHITE, height=t.BUTTON_HEIGHT, on_click=submit),
        ],
        spacing=14, scroll=ft.ScrollMode.AUTO, expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )
    return ft.Container(
        expand=True, bgcolor=t.BG, padding=ft.Padding.symmetric(vertical=16, horizontal=24),
        content=ft.SafeArea(content=body, expand=True),
    )
