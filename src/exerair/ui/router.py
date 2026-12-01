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
from exerair.ui.screens.training.calibrate import calibrate_view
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
        self._show_raw(view)
        from exerair.ui.clinic_hooks import get_hooks
        get_hooks(self).after_navigate(getattr(self, "_landscape", False))

    def _show_raw(self, view: ft.Control) -> None:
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
        from exerair.ui.screens.clinic.signup import account_type_view
        self._go(lambda: account_type_view(self))

    def patient_signup(self, e=None):
        self._go(lambda: signup_view(self))

    def home(self, e=None):
        from exerair.services import clinic as _clinic_svc
        if self.state.user and _clinic_svc.is_clinician(self.state.user.id):
            self.clinic_home()
            return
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

    def calibrate(self, mode: str):
        # Before the game: start from the last value or measure a new maximum.
        # Skips straight to the game menu when there is nothing to offer (no earlier value and no core).
        from exerair.services.calibration import previous_max

        core = getattr(self.state.link, "core", None)
        has_core = core is not None and core.connected
        if not has_core and previous_max(self.state.user.id, mode) is None:
            self.game_menu(mode)
            return
        self._go(lambda: calibrate_view(self, mode))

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

    def clinician_signup(self, e=None):
        from exerair.ui.screens.clinic.signup import clinician_signup_view
        self._go(lambda: clinician_signup_view(self))

    def clinic_home(self, e=None, note=""):
        from exerair.ui.screens.clinic.dashboard import clinic_home_view
        self._go(lambda: clinic_home_view(self, note))

    def clinic_live(self, patient):
        from exerair.ui.screens.clinic.live import clinic_live_view
        self._go(lambda: clinic_live_view(self, patient))

    def clinic_consult(self, patient, selected=None, note=""):
        from exerair.ui.screens.clinic.consult import clinic_consult_view
        self._go(lambda: clinic_consult_view(self, patient, selected, note))

    def clinic_access(self, e=None):
        from exerair.ui.screens.clinic_access import clinic_access_view
        self._go(lambda: clinic_access_view(self))

    def clinic_find(self, e=None):
        from exerair.ui.screens.clinic_find import clinic_find_view
        self._go(lambda: clinic_find_view(self))

    def logout(self, e=None):
        self.state.user = None
        self.state.link = None
        self.state.theme_mode = "system"
        self.apply_theme()
        self.welcome()
