import flet as ft

from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.components.clinic_finder import ClinicFinder
from exerair.ui.screens.clinic.look import Look


def clinic_find_view(nav) -> ft.Control:
    """Patient side: search clinics, see who is online, connect and choose what to share."""
    L = Look(nav)
    finder = ClinicFinder(nav)
    get_hooks(nav).starter = finder.loop
    return L.page([
        L.header("Find a clinic", "Connect and share your training", back=nav.consult),
        finder.control,
    ])
