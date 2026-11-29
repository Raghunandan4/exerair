from datetime import date, timedelta
from types import SimpleNamespace as NS
import copy

import flet as ft

from exerair.core.storage import db
from exerair.services import clinic, history


class LimitedId(int):
    """A patient id that remembers the oldest day a clinic may see. Only the clinic's copy of the screen
    carries it, so the patient's own app (same id, plain int) is never filtered, even in one server process."""

    cutoff = None

    def __new__(cls, value, cutoff=None):
        obj = super().__new__(cls, value)
        obj.cutoff = cutoff
        return obj


def _install_window_limit() -> None:
    """The patient's own History screen reads days through history.load_days. Wrap it so a LimitedId only
    ever gets the window the patient shared (weekly = last 7 days and so on)."""
    if getattr(history.load_days, "_clinic_limited", False):
        return
    original = history.load_days

    def limited(user_id):
        days = original(int(user_id))
        cutoff = getattr(user_id, "cutoff", None)
        if cutoff is None:
            return days
        return {d: v for d, v in days.items() if d >= cutoff}

    limited._clinic_limited = True
    limited._original = original
    history.load_days = limited


def window_report(patient_id: int, cutoff=None) -> str:
    """One line saying what the clinic can see, so an empty page is never a mystery."""
    fn = history.load_days
    base = getattr(fn, "_original", fn)
    stored = base(int(patient_id))
    inside = [d for d in stored if cutoff is None or d >= cutoff]
    if not stored:
        return "This patient has no training recorded yet."
    if not inside:
        return f"Nothing recorded inside the shared window ({len(stored)} older days exist). Ask for a longer range in Manage access."
    return f"{len(inside)} training days inside the shared window ({len(stored)} stored in total)."


def patient_user(patient_id: int, cutoff=None):
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (int(patient_id),)).fetchone()
    if row is None:
        raise LookupError("That patient no longer exists")
    data = dict(row)
    data.setdefault("age_band", "adult")
    data["id"] = LimitedId(data["id"], cutoff)
    return NS(**data)


class ViewAs:
    """Looks like the app's navigator, but for one patient: their own screens, drawn for a clinic.
    Navigation inside the screen stays inside the clinic's window."""

    def __init__(self, nav, user, back, render, notice):
        self._nav, self._back, self._render, self._notice = nav, back, render, notice
        self.page = nav.page
        try:
            state = copy.copy(nav.state)
            state.user = user
        except Exception:
            state = NS(user=user, theme_mode=getattr(nav.state, "theme_mode", "system"), link=None)
        self.state = state
        self._landscape = False

    def is_dark(self):
        return self._nav.is_dark()

    def home(self, e=None):
        self._back()

    def history(self, *a, **k):
        from exerair.ui.screens.history.overview import history_view
        self._render(history_view(self))

    def _go(self, build, landscape=False):
        self._render(build())

    def _show(self, view):
        self._render(view)

    def toast(self, text):
        self._notice(text)

    def _blocked(self, *a, **k):
        self._notice("Only the patient can open this part.")

    def __getattr__(self, name):
        if name.startswith("__") or name in ("_nav", "_back", "_render", "_notice"):
            raise AttributeError(name)
        attr = getattr(self._nav, name)
        return self._blocked if callable(attr) else attr


def draw_history(nav, L, patient, widest, back, notice):
    """The patient's History screen, limited to the window they shared, under one line saying what is inside it."""
    _install_window_limit()
    host = ft.Container(expand=True)

    def render(view):
        host.content = view
        try:
            host.update()
        except Exception:
            pass

    span = clinic.DAYS.get(widest) if widest else None
    cutoff = date.today() - timedelta(days=span - 1) if span is not None else None
    try:
        line = window_report(patient["id"], cutoff)
    except Exception as ex:
        line = f"Could not count {patient['name']}'s days: {type(ex).__name__}: {ex}"
    try:
        from exerair.ui.screens.history.overview import history_view
        proxy = ViewAs(nav, patient_user(patient["id"], cutoff), back, render, notice)
        host.content = history_view(proxy)
    except Exception as ex:
        host.content = L.card(L.muted(f"Could not draw {patient['name']}'s history: {type(ex).__name__}: {ex}", 13))
    note = ft.Container(padding=ft.Padding.symmetric(horizontal=20), content=L.muted(line, 12))
    return ft.Column([note, host], expand=True, spacing=8)
