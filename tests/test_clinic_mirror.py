from datetime import date, timedelta

from exerair.services import history
from exerair.ui.components import clinic_mirror as m


def test_window_limit_only_applies_to_the_clinics_copy(monkeypatch):
    days = {date.today(): 1, date.today() - timedelta(days=40): 2}
    monkeypatch.setattr(history, "load_days", lambda uid: days)
    m._install_window_limit()
    clinic_view = m.LimitedId(77, date.today() - timedelta(days=6))
    assert list(history.load_days(clinic_view)) == [date.today()]
    assert len(history.load_days(77)) == 2          # the patient's own app is not filtered
