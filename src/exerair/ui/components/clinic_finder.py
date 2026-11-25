import asyncio

import flet as ft

from exerair.services import clinic
from exerair.ui.screens.clinic.look import GOOD, Look, alive

RANGES = [("none", "No results"), ("weekly", "Weekly"), ("monthly", "Monthly"), ("yearly", "Yearly"), ("all", "All time")]


def current_share(scopes: dict):
    """(live shared?, widest results range shared) for one clinic."""
    live = scopes.get("live") == "approved"
    widest = "none"
    for key in ("weekly", "monthly", "yearly", "all"):       # narrow to wide, widest wins
        if scopes.get(key) == "approved":
            widest = key
    return live, widest


class ClinicFinder:
    """Search bar + clinic cards (online status, what to share, Connect / Stop sharing).

    Drop it into any patient screen:
        finder = ClinicFinder(nav)
        get_hooks(nav).starter = finder.loop      # keeps the Online badges fresh
        ...put finder.control in the screen's column...
    """

    def __init__(self, nav):
        self.nav = nav
        self.L = L = Look(nav)
        self.user = nav.state.user
        self.query = ""
        self.hits = []
        self.choice = {}        # clinic id -> {"live": bool, "range": str}
        self.notes = {}         # clinic id -> message
        p = L.p
        self.search = ft.TextField(
            hint_text="Search clinics by name or email", prefix_icon=ft.Icons.SEARCH,
            color=p.text, border_color=p.muted, hint_style=ft.TextStyle(color=p.muted),
            on_change=self._typed,
        )
        self.results = ft.Column(spacing=12)
        self.control = ft.Column(
            [L.section("Find a clinic"), self.search, self.results],
            spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.reload()

    # ---- data
    def reload(self):
        try:
            self.hits = clinic.search_clinics(self.user.id, self.query)
        except Exception as ex:
            self.hits = []
            self.notes[-1] = f"Could not search: {ex}"
        self.draw()

    def _typed(self, e):
        self.query = (self.search.value or "").strip()
        self.reload()
        self._push()

    def _push(self):
        try:
            self.results.update()
        except Exception:
            pass

    # ---- drawing
    def pill(self, label, active, on_click):
        p = self.L.p
        fg = "#FFFFFF" if active else p.text
        tick = ft.Container(
            width=16, height=16, border_radius=ft.BorderRadius.all(8), alignment=ft.Alignment.CENTER,
            bgcolor="#FFFFFF" if active else None,
            border=None if active else ft.Border.all(1.5, ft.Colors.with_opacity(0.45, p.text)),
            content=ft.Icon(ft.Icons.CHECK, size=12, color=p.mip_color) if active else None,
        )
        return ft.Container(
            padding=ft.Padding.symmetric(vertical=8, horizontal=12), border_radius=ft.BorderRadius.all(16),
            bgcolor=p.mip_color if active else ft.Colors.with_opacity(0.14, p.text), on_click=on_click,
            content=ft.Row(
                [ft.Text(label, size=self.L.sz(12), weight=ft.FontWeight.W_700, color=fg), tick],
                spacing=8, tight=True, vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        )

    def draw(self):
        L = self.L
        cards = [self.card(c) for c in self.hits]
        if not cards:
            text = "No clinic matches that search." if self.query else "No clinics yet. A clinic has to create an ExerAir clinician account first."
            cards = [L.card(L.muted(text, 13))]
        if self.notes.get(-1):
            cards.insert(0, L.card(L.text(self.notes[-1], 13, L.p.mip_color, bold=True)))
        self.results.controls = cards

    def card(self, c):
        L, p = self.L, self.L.p
        cid = c["id"]
        live_now, range_now = current_share(c["scopes"])
        connected = live_now or range_now != "none"
        pick = self.choice.setdefault(cid, {"live": live_now if connected else True, "range": range_now if connected else "monthly"})

        def toggle_live(e, cid=cid):
            self.choice[cid]["live"] = not self.choice[cid]["live"]
            self.draw()
            self._push()

        def set_range(key):
            def handler(e, cid=cid):
                self.choice[cid]["range"] = key
                self.draw()
                self._push()
            return handler

        def connect(e, c=c):
            pk = self.choice[c["id"]]
            scopes = (["live"] if pk["live"] else []) + ([] if pk["range"] == "none" else [pk["range"]])
            try:
                clinic.share_with_clinic(self.user.id, c["id"], scopes)
                self.notes[c["id"]] = "Connected. They can now see: " + ", ".join(clinic.LABELS[s].lower() for s in scopes) + "."
            except Exception as ex:
                self.notes[c["id"]] = str(ex)
            self.reload()
            self.nav.page.update()

        def stop(e, c=c):
            clinic.stop_sharing(self.user.id, c["id"])
            self.choice.pop(c["id"], None)
            self.notes[c["id"]] = "Stopped sharing with this clinic."
            self.reload()
            self.nav.page.update()

        online = L.chip("ONLINE", GOOD) if c["online"] else L.chip("OFFLINE", p.muted)
        head = ft.Row(
            [
                ft.Container(
                    width=44, height=44, bgcolor=p.mip_color, border_radius=ft.BorderRadius.all(22), alignment=ft.Alignment.CENTER,
                    content=ft.Text(c["clinic_name"][:1].upper(), size=L.sz(18), weight=ft.FontWeight.W_800, color="#FFFFFF"),
                ),
                ft.Column([L.text(c["clinic_name"], 17, bold=True), L.muted(f"{c['name']}  \u2022  {c['email']}")], spacing=2, expand=True),
                online,
            ],
            spacing=12, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        shared = [L.chip(clinic.LABELS[s], GOOD) for s in clinic.SCOPES if c["scopes"].get(s) == "approved"]
        body = [head]
        if shared:
            body.append(ft.Row([L.muted("Sharing:", 12), *shared], spacing=6, run_spacing=6, wrap=True))
        body += [
            L.muted("Share with this clinic", 12),
            ft.Row([self.pill("Live training", pick["live"], toggle_live)], spacing=8),
            ft.Row([self.pill(label, pick["range"] == key, set_range(key)) for key, label in RANGES], spacing=8, run_spacing=8, wrap=True),
        ]
        if not c["online"]:
            body.append(L.muted("Offline right now. They will see this the next time they sign in.", 12))
        buttons = [L.button("Update" if connected else "Connect and share", connect, primary=True, expand=True)]
        if connected:
            buttons.insert(0, L.button("Stop sharing", stop, expand=True))
        body.append(ft.Row(buttons, spacing=10))
        if self.notes.get(cid):
            body.append(L.text(self.notes[cid], 13, p.mip_color, bold=True))
        return L.card(ft.Column(body, spacing=10))

    # ---- keeps Online / Offline fresh while the screen is open
    async def loop(self, tok):
        nav = self.nav
        while alive(nav, tok):
            await asyncio.sleep(3)
            if not alive(nav, tok):
                return
            try:
                self.reload()
                self.results.update()
            except Exception:
                return
