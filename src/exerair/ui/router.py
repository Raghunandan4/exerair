import flet as ft

from exerair.services.profile import get_profile
from exerair.ui.orientation import enter_landscape, exit_landscape
from exerair.ui.screens.auth.login import login_view
from exerair.ui.screens.auth.signup import signup_view
from exerair.ui.screens.auth.welcome import welcome_view
from exerair.ui.screens.consult.assistant import assistant_view
from exerair.ui.screens.consult.call import call_view
from exerair.ui.screens.consult.chat import chat_view
from exerair.ui.screens.consult.home import consult_view
from exerair.ui.screens.consult.share import share_view
from exerair.ui.screens.dashboard import dashboard_view
from exerair.ui.screens.history.overview import history_view
from exerair.ui.screens.history.trophies import trophies_view
from exerair.ui.screens.profile import profile_view
from exerair.ui.screens.settings import settings_view
from exerair.ui.screens.training.connect import connect_view
from exerair.ui.screens.training.countdown import countdown_view
from exerair.ui.screens.training.game import game_view
from exerair.ui.screens.training.intro import intro_view
from exerair.ui.screens.training.menu import menu_view
from exerair.ui.screens.training.results import results_view
from exerair.ui.state import AppState


class Navigator:
    def __init__(self, page: ft.Page, state: AppState):
        self.page = page
        self.state = state
        self._build = None
        self._landscape = False

    # ---- theme ----
    def is_dark(self) -> bool:
        mode = self.state.theme_mode
        if mode == "dark":
            return True
        if mode == "light":
            return False
        try:
            return self.page.platform_brightness == ft.Brightness.DARK
        except Exception:
            return False

    def apply_theme(self) -> None:
        self.page.theme_mode = {
            "dark": ft.ThemeMode.DARK,
            "light": ft.ThemeMode.LIGHT,
        }.get(self.state.theme_mode, ft.ThemeMode.SYSTEM)

    def on_platform_change(self, e=None) -> None:
        if self.state.user and self.state.theme_mode == "system" and self._build:
            self._show(self._build())

    # ---- plumbing ----
    def _show(self, view: ft.Control) -> None:
        self.page.controls.clear()
        self.page.add(view)

    def _go(self, build, landscape: bool = False) -> None:
        if landscape != self._landscape:
            (enter_landscape if landscape else exit_landscape)(self.page)
            self._landscape = landscape
        self.page.on_keyboard_event = None
        self._build = build
        self._show(build())

    def toast(self, text: str) -> None:
        self.page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    # ---- screens ----
    def welcome(self, e=None):
        self._go(lambda: welcome_view(self.page, self.signup, self.login))

    def login(self, e=None):
        self._go(lambda: login_view(self))

    def signup(self, e=None):
        self._go(lambda: signup_view(self))

    def home(self, e=None):
        if self.state.user:
            self.state.theme_mode = get_profile(self.state.user.id).theme_mode
            self.apply_theme()
        self._go(lambda: dashboard_view(self))

    def profile(self, e=None):
        self._go(lambda: profile_view(self))

    def settings(self, e=None):
        self._go(lambda: settings_view(self))

    def history(self, e=None):
        self._go(lambda: history_view(self))

    def trophies(self, e=None):
        self._go(lambda: trophies_view(self))

    def training(self, mode: str):
        self._go(lambda: connect_view(self, mode))

    def session_intro(self, mode: str):
        self._go(lambda: intro_view(self, mode))

    def game_menu(self, mode: str):
        self._go(lambda: menu_view(self, mode), landscape=True)

    def game_countdown(self, mode: str):
        self._go(lambda: countdown_view(self, mode), landscape=True)

    def game(self, mode: str):
        self._go(lambda: game_view(self, mode), landscape=True)

    def game_results(self, mode: str, summary: dict, result: dict):
        self._go(lambda: results_view(self, mode, summary, result), landscape=True)

    def consult(self, e=None):
        self._go(lambda: consult_view(self))

    def share(self, contact_id: str, method: str):
        self._go(lambda: share_view(self, contact_id, method))

    def chat(self, contact_id: str, share_id: int | None = None):
        self._go(lambda: chat_view(self, contact_id, share_id))

    def call(self, contact_id: str, mode: str, share_id: int | None = None):
        self._go(lambda: call_view(self, contact_id, mode, share_id))

    def assistant(self, question: str | None = None):
        self._go(lambda: assistant_view(self, question))

    def logout(self, e=None):
        self.state.user = None
        self.state.link = None
        self.state.theme_mode = "system"
        self.apply_theme()
        self.welcome()
