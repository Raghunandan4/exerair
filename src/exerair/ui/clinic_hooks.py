import asyncio
import traceback

import flet as ft

from exerair.services import clinic
from exerair.ui.theme.profiles import profile_for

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


class ClinicHooks:
    """Runs after every screen change.

    - token: changes on every navigation, so refresh loops know when their screen is gone
    - starter: a loop the screen that was just built wants started
    - banner: the Clinics bar on the dashboard, if that is what is showing
    - poll: every 2 seconds. Clinic: says "I'm online" and announces patients who connected.
      Patient: pops up requests from clinics.
    """

    def __init__(self, nav):
        self.nav = nav
        self.token = 0
        self.starter = None
        self.pending_banner = None
        self.banner = None
        self.task = None
        self.dialog = None
        self.snoozed = set()
        self.announced = set()
        self.last_ids = None
        self.user_id = None

    def after_navigate(self, landscape: bool):
        try:
            self._after()
        except Exception:
            traceback.print_exc()        # never break navigation because of the clinic add-on

    def _after(self):
        nav = self.nav
        self.token += 1
        self.banner, self.pending_banner = self.pending_banner, None
        starter, self.starter = self.starter, None
        if starter is not None:
            nav.page.run_task(starter, self.token)
        if nav.state.user and self.task is None:
            self.task = nav.page.run_task(self._poll)

    async def _poll(self):
        while True:
            await asyncio.sleep(2)
            try:
                self._tick()
            except Exception:
                traceback.print_exc()

    def _tick(self):
        nav = self.nav
        user = nav.state.user
        if not user or getattr(nav, "_landscape", False):
            return
        if user.id != self.user_id:                       # someone else signed in
            self.user_id, self.snoozed, self.announced, self.last_ids = user.id, set(), set(), None
        if clinic.is_clinician(user.id):
            clinic.heartbeat(user.id)
            for link in clinic.unseen_links(user.id):
                if link["patient_id"] not in self.announced:
                    self.announced.add(link["patient_id"])
                    nav.page.show_dialog(ft.SnackBar(content=ft.Text(f"{link['name']} connected with your clinic")))
            return
        pending = clinic.pending_for_patient(user.id)
        ids = {r["id"] for r in pending}
        if ids != self.last_ids and self.banner is not None:
            self.banner.render()
            self.banner.refresh_ui()
        self.last_ids = ids
        fresh = [r for r in pending if r["id"] not in self.snoozed]
        if fresh and self.dialog is None:
            self.show_request(fresh[0])

    def show_request(self, req):
        nav = self.nav
        user = nav.state.user
        p = profile_for(user.age_band, dark=nav.is_dark())
        sz = lambda x: x * p.text_scale
        white = "#FFFFFF"

        def answer(approve):
            def handler(e):
                clinic.decide(req["id"], user.id, approve)
                self._close()
                nav.toast(f"{req['clinic_name']}: {'approved' if approve else 'denied'}")
                if self.banner is not None:
                    self.banner.render()
                    self.banner.refresh_ui()
            return handler

        def later(e):
            self.snoozed.add(req["id"])
            self._close()

        def pill(label, on_click, filled, expand=False):
            return ft.Container(
                expand=expand, alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(vertical=13, horizontal=16),
                bgcolor=p.mip_color if filled else ft.Colors.with_opacity(0.14, p.text),
                border_radius=ft.BorderRadius.all(p.radius), on_click=on_click,
                content=ft.Text(label, size=sz(14), weight=ft.FontWeight.W_700, color=white if filled else p.text),
            )

        title = ft.Row(
            [
                ft.Container(
                    width=40, height=40, bgcolor=p.mip_color, border_radius=ft.BorderRadius.all(20),
                    alignment=ft.Alignment.CENTER, content=ft.Icon(ft.Icons.MEDICAL_SERVICES, color=white, size=sz(22)),
                ),
                ft.Text("Clinic request", size=sz(20), weight=ft.FontWeight.W_800, color=p.text),
            ],
            spacing=12,
        )
        body = ft.Column(
            [
                ft.Text(req["clinic_name"], size=sz(18), weight=ft.FontWeight.W_700, color=p.text),
                ft.Text(req["clinician_email"], size=sz(12), color=p.muted),
                ft.Text(f"They would like to {ASK[req['scope']]}. You can take this back any time from Clinics.", size=sz(14), color=p.text),
                ft.Container(height=8),
                pill("Approve", answer(True), True),
                ft.Row([pill("Not now", later, False, expand=True), pill("Deny", answer(False), False, expand=True)], spacing=14),
            ],
            spacing=12, tight=True, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.dialog = ft.AlertDialog(modal=True, bgcolor=p.card_bg, title=title, content=body)
        nav.page.show_dialog(self.dialog)

    def _close(self):
        self.dialog = None
        try:
            self.nav.page.pop_dialog()
        except Exception:
            traceback.print_exc()
