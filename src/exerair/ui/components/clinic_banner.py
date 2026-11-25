import flet as ft

from exerair.services import clinic


class ClinicBanner:
    """The Clinics bar on the patient dashboard: accent gradient, shows what is going on at a glance."""

    def __init__(self, nav, p, sz, border):
        self.nav, self.p, self.sz = nav, p, sz
        self.control = ft.Container(
            border_radius=ft.BorderRadius.all(p.radius), padding=ft.Padding.symmetric(vertical=14, horizontal=16),
            gradient=ft.LinearGradient(
                begin=ft.Alignment.TOP_CENTER, end=ft.Alignment.BOTTOM_CENTER,
                colors=[p.mip_color, ft.Colors.with_opacity(0.78, p.mip_color)],
            ),
        )
        self.render()

    def render(self):
        p, sz, nav = self.p, self.sz, self.nav
        user = nav.state.user
        pending = clinic.pending_for_patient(user.id)
        grants = clinic.grants_of_patient(user.id)
        white = "#FFFFFF"
        n = len({g["clinic_name"] for g in grants})
        if pending:
            sub = f"{pending[0]['clinic_name']} wants to connect"
            badge = ft.Container(
                padding=ft.Padding.symmetric(vertical=4, horizontal=10), bgcolor=white,
                border_radius=ft.BorderRadius.all(12),
                content=ft.Text(f"{len(pending)} new", size=sz(12), weight=ft.FontWeight.W_800, color=p.mip_color),
            )
            handler = lambda e: self._open_request(pending[0])
        else:
            sub = "No clinic connected" if n == 0 else (f"{n} clinic can see your training" if n == 1 else f"{n} clinics can see your training")
            badge = ft.Icon(ft.Icons.CHEVRON_RIGHT, color=white)
            handler = (lambda e: nav.clinic_find()) if n == 0 else (lambda e: nav.clinic_access())
        self.control.on_click = handler
        self.control.content = ft.Row(
            [
                ft.Container(
                    width=42, height=42, bgcolor=ft.Colors.with_opacity(0.25, white),
                    border_radius=ft.BorderRadius.all(21), alignment=ft.Alignment.CENTER,
                    content=ft.Icon(ft.Icons.MEDICAL_SERVICES, color=white, size=sz(22)),
                ),
                ft.Column(
                    [
                        ft.Text("Clinics", size=sz(16), weight=ft.FontWeight.W_800, color=white),
                        ft.Text(sub, size=sz(12), color=white),
                    ],
                    spacing=1, expand=True,
                ),
                badge,
            ],
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

    def _open_request(self, req):
        from exerair.ui.clinic_hooks import get_hooks
        hooks = get_hooks(self.nav)
        hooks.snoozed.discard(req["id"])
        hooks.show_request(req)

    def refresh_ui(self):
        try:
            self.control.update()
        except Exception:
            pass


def build_clinic_banner(nav, p, sz, border):
    from exerair.ui.clinic_hooks import get_hooks
    banner = ClinicBanner(nav, p, sz, border)
    get_hooks(nav).pending_banner = banner
    return banner.control
