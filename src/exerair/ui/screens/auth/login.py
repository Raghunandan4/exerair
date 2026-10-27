import flet as ft

from exerair.services.auth import AuthError, authenticate
from exerair.ui.components.auth_layout import auth_layout
from exerair.ui.components.inputs import error_text, primary_button, text_field


def login_view(nav) -> ft.Control:
    email = text_field("Email")
    password = text_field("Password", password=True)
    error = error_text()

    def submit(e):
        try:
            nav.state.user = authenticate(email.value or "", password.value or "")
        except AuthError as ex:
            error.value = str(ex)
            error.visible = True
            error.update()
            return
        nav.home()

    return auth_layout(
        "Welcome back",
        "Log in to continue your training.",
        [email, password, error, primary_button("Log in", submit)],
        on_back=nav.welcome,
    )
