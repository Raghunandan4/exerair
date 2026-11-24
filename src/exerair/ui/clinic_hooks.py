import asyncio
import traceback

import flet as ft

from exerair.services import clinic


def get_hooks(nav):
    if not hasattr(nav, "_clinic"):
        nav._clinic = ClinicHooks(nav)
    return nav._clinic


class ClinicHooks:
    """Runs after every screen change.

    - token: changes on every navigation, so refresh loops know when their screen is gone
    - starter: a loop the screen that was just built wants started
    - banner: the Clinics card on the dashboard, if that is what is showing
    - poll: every 2 seconds, looks for new clinic requests for the signed-in patient
    """

    def __init__(self, nav):
        self.nav = nav
        self.token = 0
        self.starter = None
        self.pending_banner = None
        self.banner = None
        self.task = None
        self.snoozed = set()
        self.known = set()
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
                await self._tick()
            except Exception:
                traceback.print_exc()

    async def _tick(self):
        nav = self.nav
        user = nav.state.user
        if not user or getattr(nav, "_landscape", False):
            return
        if user.id != self.user_id:                       # someone else signed in
            self.user_id, self.known, self.snoozed, self.last_ids = user.id, set(), set(), None
        if clinic.is_clinician(user.id):
            return
        pending = clinic.pending_for_patient(user.id)
        ids = {r["id"] for r in pending}
        new = [r for r in pending if r["id"] not in self.known]
        changed = ids != self.last_ids
        self.last_ids = ids
        if self.banner is not None:
            if changed:
                self.banner.render()
                self.banner.refresh_ui()
                if new:
                    await self.banner.pop()
            self.known |= ids
        elif new:
            self.known |= ids
            who = new[0]["clinic_name"]
            nav.page.show_dialog(ft.SnackBar(content=ft.Text(f"{who} wants to connect. Open Home to answer.")))
