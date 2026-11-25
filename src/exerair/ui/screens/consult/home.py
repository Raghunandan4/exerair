import traceback

import flet as ft

from exerair.ui.screens.consult.home_classic import consult_view as _classic_view


def consult_view(nav) -> ft.Control:
    """Consult a clinic: doctors, then clinicians (search, connect, access), then the assistant.
    If the new layout fails, the old screen is shown and the reason pops up at the bottom."""
    try:
        from exerair.ui.screens.consult.hub import hub_view
        return hub_view(nav)
    except Exception as ex:
        traceback.print_exc()
        try:
            nav.page.show_dialog(ft.SnackBar(content=ft.Text(f"Consult layout error: {type(ex).__name__}: {ex}")))
        except Exception:
            pass
        return _classic_view(nav)
