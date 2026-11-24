import asyncio

import flet as ft

from exerair.services import clinic

ASK = {
    "live": "watch your breathing training live",
    "weekly": "see your results for the last 7 days",
    "monthly": "see your results for the last 30 days",
    "yearly": "see your results for the last 365 days",
    "all": "see all of your results",
}


def _container(**kw):
    """A container that animates when supported by this Flet version."""
    try:
        return ft.Container(
            scale=1,
            animate=ft.Animation(350, ft.AnimationCurve.EASE_OUT_BACK),
            animate_scale=ft.Animation(350, ft.AnimationCurve.EASE_OUT_BACK),
            **kw,
        )
    except Exception:
        return ft.Container(**kw)


class ClinicBanner:
    """The Clinics card on the patient dashboard.

    Quiet when nothing is going on. When a clinic asks to connect it grows into a big card
    with Approve / Deny buttons and pops in.
    """

    def __init__(self, nav, p, sz, border):
        self.nav, self.p, self.sz, self.border = nav, p, sz, border
        self.control = _container(
            border_radius=ft.BorderRadius.all(p.radius), padding=16, bgcolor=p.card_bg, border=border,
        )
        self.render()

    # ---- pieces
    def _icon(self, color, bg):
        return ft.Container(
            width=44, height=44, bgcolor=bg, border_radius=ft.BorderRadius.all(22),
            alignment=ft.Alignment.CENTER,
            content=ft.Icon(ft.Icons.MEDICAL_SERVICES, color=color, size=self.sz(24)),
        )

    def _pill(self, label, on_click, filled, fg, bg):
        return ft.Container(
            expand=True,
            padding=ft.Padding.symmetric(vertical=11, horizontal=10),
            bgcolor=bg if filled else ft.Colors.with_opacity(0.22, "#FFFFFF"),
            border_radius=ft.BorderRadius.all(self.p.radius),
            alignment=ft.Alignment.CENTER,
            on_click=on_click,
            content=ft.Text(label, size=self.sz(14), weight=ft.FontWeight.W_700, color=fg),
        )

    def _answer(self, req, approve):
        def handler(e):
            clinic.decide(req["id"], self.nav.state.user.id, approve)
            self.nav.toast(f"{req['clinic_name']}: {'approved' if approve else 'denied'}")
            self.render()
            self.refresh_ui()
        return handler

    def _later(self, req):
        def handler(e):
            hooks = getattr(self.nav, "_clinic", None)
            if hooks is not None:
                hooks.snoozed.add(req["id"])
            self.render()
            self.refresh_ui()
        return handler

    # ---- states
    def render(self):
        p, sz = self.p, self.sz
        user = self.nav.state.user
        hooks = getattr(self.nav, "_clinic", None)
        snoozed = hooks.snoozed if hooks is not None else set()
        pending = [r for r in clinic.pending_for_patient(user.id) if r["id"] not in snoozed]
        grants = clinic.grants_of_patient(user.id)
        c = self.control
        if pending:
            req = pending[0]
            more = f"  (+{len(pending) - 1} more)" if len(pending) > 1 else ""
            white = "#FFFFFF"
            c.bgcolor = p.mip_color
            c.border = None
            c.padding = 22
            c.on_click = None
            c.content = ft.Column(
                [
                    ft.Row(
                        [
                            self._icon(p.mip_color, white),
                            ft.Column(
                                [
                                    ft.Text(f"{req['clinic_name']} wants to connect{more}", size=sz(18), weight=ft.FontWeight.W_800, color=white),
                                    ft.Text(req["clinician_email"], size=sz(12), color=white),
                                ],
                                spacing=2, expand=True,
                            ),
                        ],
                        spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(f"They would like to {ASK[req['scope']]}. You can take this back any time.", size=sz(14), color=white),
                    ft.Row(
                        [
                            self._pill("Not now", self._later(req), False, white, white),
                            self._pill("Deny", self._answer(req, False), False, white, white),
                            self._pill("Approve", self._answer(req, True), True, p.mip_color, white),
                        ],
                        spacing=8,
                    ),
                ],
                spacing=14,
            )
        else:
            n = len({g["clinic_name"] for g in grants})
            sub = "No clinic connected" if n == 0 else (f"{n} clinic can see your training" if n == 1 else f"{n} clinics can see your training")
            c.bgcolor = p.card_bg
            c.border = self.border
            c.padding = 16
            c.on_click = lambda e: self.nav.clinic_access()
            c.content = ft.Row(
                [
                    self._icon("#FFFFFF", p.mip_color),
                    ft.Column(
                        [
                            ft.Text("Clinics", size=sz(16), weight=ft.FontWeight.W_700, color=p.text),
                            ft.Text(sub, size=sz(12), color=p.muted),
                        ],
                        spacing=2, expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=p.muted),
                ],
                spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
            )

    def refresh_ui(self):
        try:
            self.control.update()
        except Exception:
            pass

    async def pop(self):
        """Little bounce so the card is noticed."""
        try:
            self.control.scale = 0.9
            self.control.update()
            await asyncio.sleep(0.06)
            self.control.scale = 1
            self.control.update()
        except Exception:
            pass


def build_clinic_banner(nav, p, sz, border):
    from exerair.ui.clinic_hooks import get_hooks
    banner = ClinicBanner(nav, p, sz, border)
    get_hooks(nav).pending_banner = banner
    return banner.control
