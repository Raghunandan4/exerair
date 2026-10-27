import flet as ft

from exerair.services.auth import AuthError, authenticate, create_user
from exerair.ui.components.auth_layout import auth_layout
from exerair.ui.components.inputs import (
    ChoiceChips,
    error_text,
    primary_button,
    text_field,
)
from exerair.ui.theme import tokens as t


def signup_view(nav) -> ft.Control:
    name = text_field("Full name")
    email = text_field("Email")
    password = text_field("Password (8+ characters)", password=True)
    confirm = text_field("Confirm password", password=True)
    age = ChoiceChips(
        [("child", "Under 13"), ("adult", "13 - 64"), ("senior", "65+")],
        value="adult",
    )
    error = error_text()

    def fail(msg):
        error.value = msg
        error.visible = True
        error.update()

    def submit(e):
        if (password.value or "") != (confirm.value or ""):
            return fail("Passwords do not match.")
        try:
            create_user(
                email.value or "",
                name.value or "",
                password.value or "",
                role="patient",
                age_band=age.value,
            )
            nav.state.user = authenticate(email.value, password.value)
        except AuthError as ex:
            return fail(str(ex))
        nav.home()

    return auth_layout(
        "Create account",
        "Patient account. Clinic accounts are set up by an admin.",
        [
            name,
            email,
            password,
            confirm,
            ft.Text("Age group", size=14, color=t.WHITE),
            age.control,
            error,
            primary_button("Sign up", submit),
        ],
        on_back=nav.welcome,
    )
