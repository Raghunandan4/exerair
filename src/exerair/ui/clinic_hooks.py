import asyncio
import traceback

import flet as ft

from exerair.services import clinic

MAROON = "#8C1D40"
GOLD = "#FFC627"
ASK = {
    "live": "watch your breathing training live while you do it",
    "weekly": "see your training results for the last 7 days",
    "monthly": "see your training results for the last 30 days",
    "yearly": "see your training results for the last 365 days",
    "all": "see all of your training results",
}


def get_hooks(nav):
    if not hasattr(nav, "_clinic"):
        nav._clinic = ClinicHooks(nav)
    return nav._clinic


def open_dialog(page, dlg):
    if hasattr(page, "show_dialog"):
        page.show_dialog(dlg)
    else:
        page.open(dlg)


def close_dialog(page, dlg):
    if hasattr(page, "pop_dialog"):
        page.pop_dialog()
    else:
        page.close(dlg)


def action_button(label, on_click, primary=False):
    return ft.Container(
        padding=ft.Padding.symmetric(vertical=8, horizontal=14),
        bgcolor=MAROON if primary else ft.Colors.with_opacity(0.10, ft.Colors.ON_SURFACE),
        border_radius=ft.BorderRadius.all(8),
        on_click=on_click,
        content=ft.Text(label, weight=ft.FontWeight.BOLD, color="#FFFFFF" if primary else None),
    )


class ClinicHooks:
    """Runs after every screen change.

    - token: changes on every navigation, so refresh loops know when their screen is gone
    - starter: a loop the screen that was just built wants started
    - patients get a CLINICS button and a pop-up when a clinic asks for access
    """

    def __init__(self, nav):
        self.nav = nav
        self.token = 0
        self.starter = None
        self.count_txt = ft.Text("CLINICS", size=11, weight=ft.FontWeight.BOLD, color="#FFFFFF")
        self.badge = ft.Container(
            left=10,
            bottom=10,
            visible=False,
            padding=ft.Padding.symmetric(vertical=6, horizontal=10),
            bgcolor=MAROON,
            border=ft.Border.all(1, GOLD),
            border_radius=ft.BorderRadius.all(14),
            on_click=lambda e: self.nav.clinic_access(),
            content=ft.Row(
                [ft.Icon(ft.Icons.MEDICAL_SERVICES_OUTLINED, size=14, color=GOLD), self.count_txt],
                spacing=6, tight=True,
            ),
        )
        self.attached = False
        self.task = None
        self.dialog = None
        self.snoozed = set()

    def after_navigate(self, landscape: bool):
        try:
            self._after(landscape)
        except Exception:
            traceback.print_exc()        # never break navigation because of the clinic add-on

    def _after(self, landscape: bool):
        nav = self.nav
        self.token += 1
        user = nav.state.user
        show = False
        if user and getattr(user, "role", "patient") != "moderator":
            show = (not landscape) and not clinic.is_clinician(user.id)
        self.badge.visible = show
        if not self.attached:
            nav.page.overlay.append(self.badge)
            self.attached = True
        nav.page.update()
        starter, self.starter = self.starter, None
        if starter is not None:
            nav.page.run_task(starter, self.token)
        if user and self.task is None:
            self.task = nav.page.run_task(self._poll)

    async def _poll(self):
        while True:
            await asyncio.sleep(2)
            try:
                self._tick()
            except Exception:
                pass

    def _tick(self):
        nav = self.nav
        user = nav.state.user
        if not user or getattr(nav, "_landscape", False) or not self.badge.visible:
            return
        pending = clinic.pending_for_patient(user.id)
        self.count_txt.value = f"CLINICS ({len(pending)})" if pending else "CLINICS"
        self.badge.bgcolor = "#B3261E" if pending else MAROON
        self.badge.update()
        fresh = [r for r in pending if r["id"] not in self.snoozed]
        if fresh and self.dialog is None:
            self._show_request(fresh[0])

    def _show_request(self, req):
        nav = self.nav
        user = nav.state.user

        def finish(approve):
            def handler(e):
                clinic.decide(req["id"], user.id, approve)
                self._close()
                nav.toast(f"{req['clinic_name']}: {'approved' if approve else 'denied'}")
            return handler

        def later(e):
            self.snoozed.add(req["id"])
            self._close()

        self.dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Clinic access request"),
            content=ft.Text(
                f"{req['clinic_name']} ({req['clinician_email']}) would like to {ASK[req['scope']]}.\n\n"
                "You can take this back at any time from CLINICS."
            ),
            actions=[
                action_button("Later", later),
                action_button("Deny", finish(False)),
                action_button("Approve", finish(True), primary=True),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        open_dialog(nav.page, self.dialog)

    def _close(self):
        dlg, self.dialog = self.dialog, None
        try:
            close_dialog(self.nav.page, dlg)
        except Exception:
            pass
