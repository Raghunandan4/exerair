import asyncio

import flet as ft

from exerair.services import clinic, live
from exerair.ui.clinic_hooks import get_hooks
from exerair.ui.components.clinic_mirror import draw_history
from exerair.ui.screens.clinic.look import BAD, GOOD, WARN, Look, alive


def _bar(L, frac, color, height=10):
    """A thin progress bar, drawn here so it works with any version of look.py."""
    on = max(1, min(99, int(round(max(0.0, min(frac, 1.0)) * 100))))
    return ft.Container(
        height=height, border_radius=height / 2, clip_behavior=ft.ClipBehavior.HARD_EDGE,
        bgcolor=ft.Colors.with_opacity(0.18, L.p.text),
        content=ft.Row([ft.Container(expand=on, bgcolor=color), ft.Container(expand=100 - on)], spacing=0),
    )


def _background(L):
    return L.background() if hasattr(L, "background") else {}


def clinic_consult_view(nav, patient, selected=None, note=""):
    L = Look(nav)
    p = L.p
    cid, pid = nav.state.user.id, patient["id"]
    statuses = clinic.status_map(cid, pid)
    granted_time = [s for s in clinic.TIME_SCOPES if statuses.get(s) == "approved"]
    widest = max(granted_time, key=lambda s: clinic.RANK[s]) if granted_time else None
    live_ok = statuses.get("live") == "approved"
    try:
        clinic.mark_links_seen(cid, pid)
    except Exception:
        pass

    def notice(text):
        nav.page.show_dialog(ft.SnackBar(content=ft.Text(text)))

    def close(e=None):
        try:
            nav.page.pop_dialog()
        except Exception:
            pass

    def again(scope, fresh):
        def handler(e):
            try:
                if fresh:
                    r = clinic.request_access(cid, patient["email"], scope)
                    msg = (f"{clinic.LABELS[scope]}: already approved." if r["status"] == "approved"
                           else f"{clinic.LABELS[scope]}: request sent to {patient['name']}.")
                else:
                    clinic.resend_request(cid, pid, scope)
                    msg = f"{clinic.LABELS[scope]}: request sent again."
            except Exception as ex:
                msg = str(ex)
            close()
            nav.clinic_consult(patient, note=msg)
        return handler

    def cancel(scope):
        def handler(e):
            try:
                clinic.cancel_request(cid, pid, scope)
                msg = f"{clinic.LABELS[scope]}: request cancelled."
            except Exception as ex:
                msg = str(ex)
            close()
            nav.clinic_consult(patient, note=msg)
        return handler

    def open_access(e):
        rows = []
        top = max((clinic.RANK[s] for s in granted_time), default=0)
        for s in clinic.SCOPES:
            st = statuses.get(s)
            covered = s in clinic.TIME_SCOPES and st != "approved" and clinic.RANK[s] <= top
            if st == "approved":
                tag, buttons = L.chip("approved", GOOD), []
            elif covered:
                tag, buttons = L.chip("included", p.muted), []
            elif st == "pending":
                tag = L.chip("waiting", WARN)
                buttons = [L.button("Cancel", cancel(s)), L.button("Resend", again(s, False), primary=True)]
            elif st in ("denied", "revoked"):
                tag = L.chip("denied" if st == "denied" else "taken back", BAD)
                buttons = [L.button("Ask again", again(s, False), primary=True)]
            else:
                tag, buttons = L.chip("not asked", p.muted), [L.button("Ask", again(s, True), primary=True)]
            rows.append(ft.Column([
                ft.Row([ft.Container(expand=True, content=L.text(clinic.LABELS[s], 14, bold=True)), tag],
                       vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Row(buttons, spacing=8, alignment=ft.MainAxisAlignment.END) if buttons else ft.Container(height=0),
            ], spacing=6))
        rows.append(ft.Container(height=4))
        rows.append(L.button("Close", close))
        nav.page.show_dialog(ft.AlertDialog(
            modal=True, bgcolor=p.card_bg,
            title=ft.Text(f"Access to {patient['name']}", size=L.sz(18), weight=ft.FontWeight.W_800, color=p.text),
            content=ft.Column(rows, spacing=14, tight=True, scroll=ft.ScrollMode.AUTO,
                              horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        ))

    chip_box = ft.Container()
    now_txt = L.text("--", 22, bold=True)
    sub_txt = L.muted("", 12)
    bar_box = ft.Container(content=_bar(L, 0, p.mip_color))

    def set_chip(label, color):
        chip_box.content = L.chip(label, color)

    set_chip("CONNECTING" if live_ok else "LIVE NOT SHARED", WARN if live_ok else p.muted)
    if not live_ok:
        sub_txt.value = "Ask for live training in Manage access to watch a session as it happens."

    def update_strip():
        if not live_ok:
            return
        try:
            data = live.read(cid, pid, 10 ** 9)
        except PermissionError:
            set_chip("ACCESS TAKEN BACK", BAD)
            return
        st = data.get("state")
        if st:
            val = st.get("pressure", 0)
            tgt = st.get("target", 0)
            reached = val >= tgt and val > 0
            set_chip("TRAINING NOW", GOOD)
            now_txt.value = f"{val:g} cmH\u2082O"
            bar_box.content = _bar(L, val / max(st.get("scale", 1), 1), GOOD if reached else p.mip_color)
            sub_txt.value = f"Target {tgt}  \u2022  {str(st.get('label', '')).title()}  \u2022  {st.get('time_left', 0):.0f}s left on this try"
        else:
            set_chip("NOT TRAINING", p.muted)
            now_txt.value = "--"
            bar_box.content = _bar(L, 0, p.mip_color)
            sub_txt.value = "Waiting for the patient to start training."

    update_strip()
    strip = L.card(ft.Column([
        ft.Row([chip_box, ft.Container(expand=True), now_txt], vertical_alignment=ft.CrossAxisAlignment.CENTER),
        bar_box, sub_txt,
    ], spacing=8), padding=14)

    shared = [L.chip(clinic.LABELS[s], GOOD) for s in clinic.SCOPES if statuses.get(s) == "approved"]
    sharing_row = ft.Row([L.muted("Sharing:", 12), *(shared or [L.muted("nothing yet", 12)])],
                         spacing=6, run_spacing=6, wrap=True)
    if widest:
        history_host = draw_history(nav, L, patient, widest, lambda: nav.clinic_home(), notice)
    else:
        history_host = ft.Container(padding=ft.Padding.symmetric(horizontal=20), content=L.card(L.muted(
            "No training results are shared yet. Open Manage access to ask for them. "
            "This page fills in by itself when the patient approves.", 13)))

    async def watch(tok):
        n = 0
        while alive(nav, tok):
            await asyncio.sleep(1)
            if not alive(nav, tok):
                return
            n += 1
            try:
                update_strip()
                nav.page.update()
                if n % 2 == 0 and clinic.status_map(cid, pid) != statuses:
                    nav.clinic_consult(patient, note="Access updated.")
                    return
            except Exception:
                return

    get_hooks(nav).starter = watch
    chrome = [
        L.header(patient["name"], "Consultation", back=lambda e: nav.clinic_home()),
        L.patient_tabs(patient, "consult"),
        L.text(note, 13, p.mip_color, bold=True) if note else ft.Container(height=0),
        strip,
        ft.Row([ft.Container(expand=True, content=sharing_row), L.button("Manage access", open_access)], spacing=8,
               vertical_alignment=ft.CrossAxisAlignment.CENTER),
    ]
    page_h = int(nav.page.height or 900)
    history_box = ft.Container(height=max(page_h - 60, 560), content=history_host) if widest else history_host
    top = ft.Container(
        padding=ft.Padding.symmetric(horizontal=20),
        content=ft.Column(chrome, spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
    )
    body = ft.Column([top, history_box], scroll=ft.ScrollMode.AUTO, expand=True, spacing=12,
                     horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    return ft.Container(
        expand=True, padding=ft.Padding.symmetric(vertical=12, horizontal=0),
        content=ft.SafeArea(content=body, expand=True), **_background(L),
    )
