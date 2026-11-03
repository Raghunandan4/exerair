import flet as ft

from exerair.ui.screens.auth.login import login_view
from exerair.ui.screens.auth.signup import signup_view
from exerair.ui.screens.auth.welcome import welcome_view
from exerair.ui.screens.dashboard import dashboard_view
from exerair.ui.screens.history.overview import history_view
from exerair.ui.screens.history.trophies import trophies_view
from exerair.ui.screens.profile import profile_view
from exerair.ui.screens.training.connect import connect_view
from exerair.ui.state import AppState


class Navigator:
    def __init__(self, page: ft.Page, state: AppState):
        self.page = page
        self.state = state

    def _show(self, view: ft.Control) -> None:
        self.page.controls.clear()
        self.page.add(view)

    def toast(self, text: str) -> None:
        self.page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    def welcome(self, e=None):
        self._show(welcome_view(self.page, self.signup, self.login))

    def login(self, e=None):
        self._show(login_view(self))

    def signup(self, e=None):
        self._show(signup_view(self))

    def home(self, e=None):
        self._show(dashboard_view(self))

    def profile(self, e=None):
        self._show(profile_view(self))

    def history(self, e=None):
        self._show(history_view(self))

    def trophies(self, e=None):
        self._show(trophies_view(self))

    def training(self, mode: str):
        self._show(connect_view(self, mode))

    def logout(self, e=None):
        self.state.user = None
        self.state.link = None
        self.welcome()
