import flet as ft

from exerair.services import auth, clinic

MAROON = "#8C1D40"
GOLD = "#FFC627"


def _soft():
    return ft.Colors.with_opacity(0.08, ft.Colors.ON_SURFACE)


def _option(title, subtitle, icon, on_click):
    return ft.Container(
        padding=18,
        bgcolor=_soft(),
        border=ft.Border.all(1, ft.Colors.with_opacity(0.25, ft.Colors.ON_SURFACE)),
        border_radius=ft.BorderRadius.all(14),
        on_click=on_click,
        content=ft.Row(
            [
                ft.Icon(icon, size=34, color=GOLD),
                ft.Column(
                    [ft.Text(title, size=18, weight=ft.FontWeight.BOLD), ft.Text(subtitle, size=12, opacity=0.75)],
                    spacing=3, expand=True,
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT),
            ],
            spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def account_type_view(nav):
    """Step 1 of signup: who is creating the account?"""
    return ft.Container(
        expand=True, padding=20,
        content=ft.SafeArea(
            expand=True,
            content=ft.Column(
                [
                    ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=nav.welcome), ft.Text("Create account", size=24, weight=ft.FontWeight.BOLD)]),
                    ft.Text("I am a...", size=14, opacity=0.75),
                    _option("Patient / Trainer", "Train your breathing, play the game, track progress.", ft.Icons.AIR, nav.patient_signup),
                    _option("Doctor / Clinician", "Follow patients who give you permission, watch live training, review results.", ft.Icons.MEDICAL_SERVICES_OUTLINED, nav.clinician_signup),
                ],
                spacing=14, scroll=ft.ScrollMode.AUTO, expand=True,
            ),
        ),
    )


def clinician_signup_view(nav):
    """Step 2 for clinicians: a short form, then straight to the clinic dashboard."""
    name = ft.TextField(label="Your full name")
    clinic_name = ft.TextField(label="Clinic or practice name")
    email = ft.TextField(label="Email", keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(label="Password", password=True, can_reveal_password=True)
    confirm = ft.TextField(label="Confirm password", password=True, can_reveal_password=True)
    msg = ft.Text("", color="#FF6B6B", size=12)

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

    toggle = ft.Row(
        [
            ft.Container(
                padding=ft.Padding.symmetric(vertical=8, horizontal=14), border_radius=ft.BorderRadius.all(8),
                bgcolor=_soft(), on_click=nav.patient_signup, content=ft.Text("Patient / Trainer"),
            ),
            ft.Container(
                padding=ft.Padding.symmetric(vertical=8, horizontal=14), border_radius=ft.BorderRadius.all(8),
                bgcolor=MAROON, content=ft.Text("Doctor / Clinician", color="#FFFFFF", weight=ft.FontWeight.BOLD),
            ),
        ],
        spacing=8,
    )
    return ft.Container(
        expand=True, padding=20,
        content=ft.SafeArea(
            expand=True,
            content=ft.Column(
                [
                    ft.Row([ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=nav.signup), ft.Text("Clinician account", size=24, weight=ft.FontWeight.BOLD)]),
                    toggle,
                    name, clinic_name, email, password, confirm, msg,
                    ft.Container(
                        padding=ft.Padding.symmetric(vertical=12, horizontal=18), bgcolor=MAROON,
                        border=ft.Border.all(1, GOLD), border_radius=ft.BorderRadius.all(10), on_click=submit,
                        content=ft.Text("Create clinician account", color="#FFFFFF", weight=ft.FontWeight.BOLD),
                    ),
                ],
                spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
            ),
        ),
    )
