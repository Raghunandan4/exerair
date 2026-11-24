from datetime import date, timedelta

import flet as ft

from exerair.services import clinic, history
from exerair.ui.screens.clinic.look import BAD, GOOD, WARN, Look


def _vals(s):
    return (
        getattr(s, "mip_reps", 0) or 0, getattr(s, "mip_peak", 0) or 0,
        getattr(s, "mep_reps", 0) or 0, getattr(s, "mep_peak", 0) or 0,
    )


def clinic_consult_view(nav, patient, selected=None, note=""):
    L = Look(nav)
    p = L.p
    cid, pid = nav.state.user.id, patient["id"]
    statuses = clinic.status_map(cid, pid)
    granted_time = [s for s in clinic.TIME_SCOPES if statuses.get(s) == "approved"]
    if selected not in granted_time:
        selected = max(granted_time, key=lambda s: clinic.RANK[s]) if granted_time else None

    def request(scope):
        def handler(e):
            try:
                r = clinic.request_access(cid, patient["email"], scope)
                msg = (
                    f"{clinic.LABELS[scope]}: already approved." if r["status"] == "approved"
                    else f"{clinic.LABELS[scope]}: request sent to {patient['name']}." if r["created"]
                    else f"{clinic.LABELS[scope]}: still waiting for {patient['name']}."
                )
            except Exception as ex:
                msg = str(ex)
            nav.clinic_consult(patient, selected=selected, note=msg)
        return handler

    widest = max((clinic.RANK[s] for s in granted_time), default=0)
    access = []
    for s in clinic.SCOPES:
        st = statuses.get(s)
        covered = s in clinic.TIME_SCOPES and st != "approved" and clinic.RANK[s] <= widest
        if st == "approved":
            tag = L.chip("approved", GOOD)
        elif covered:
            tag = L.chip("included", p.muted)
        elif st == "pending":
            tag = L.chip("waiting", WARN)
        elif st in ("denied", "revoked"):
            tag = L.chip(st, BAD)
        else:
            tag = L.chip("not asked", p.muted)
        can_ask = st not in ("approved", "pending") and not covered
        access.append(ft.Row(
            [ft.Container(expand=True, content=L.text(clinic.LABELS[s], 14, bold=True)), tag,
             L.button("Ask again" if st in ("denied", "revoked") else "Ask", request(s), enabled=can_ask)],
            spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ))

    blocks = []
    if not selected:
        blocks.append(L.card(L.muted("No training data is approved yet. Ask for weekly, monthly, yearly or all-time data above.", 13)))
    else:
        clinic.log_access(cid, pid, f"Viewed {clinic.LABELS[selected].lower()}")
        span = clinic.DAYS[selected]
        cutoff = None if span is None else date.today() - timedelta(days=span - 1)
        picked = sorted(
            ((d, s) for d, s in history.load_days(pid).items() if cutoff is None or d >= cutoff),
            key=lambda x: x[0], reverse=True,
        )
        tot_reps = sum(_vals(s)[0] + _vals(s)[2] for _, s in picked)
        best_mip = max((_vals(s)[1] for _, s in picked), default=0)
        best_mep = max((_vals(s)[3] for _, s in picked), default=0)
        avg = (tot_reps / len(picked)) if picked else 0

        def stat(label, value):
            return L.card(ft.Column([L.muted(label, 11), ft.Text(str(value), size=L.sz(24), weight=ft.FontWeight.W_800, color=p.mip_color)], spacing=2), padding=14, expand=True)

        ranges = ft.Row(
            [L.button(clinic.LABELS[s], lambda e, s=s: nav.clinic_consult(patient, selected=s), primary=s == selected) for s in granted_time],
            spacing=8, run_spacing=8, wrap=True,
        )

        def row(cells, header=False):
            color = p.muted if header else p.text
            weights = (3, 2, 2, 2, 2)
            return ft.Row(
                [ft.Container(expand=w, content=ft.Text(str(c), size=L.sz(12), color=color, weight=ft.FontWeight.W_700 if header else ft.FontWeight.W_400)) for c, w in zip(cells, weights)],
                spacing=4,
            )

        table = [row(["Date", "In reps", "In peak", "Out reps", "Out peak"], True)]
        for d, s in picked[:60]:
            v = _vals(s)
            table.append(row([d.strftime("%b %d"), v[0], f"{v[1]:g}", v[2], f"{v[3]:g}"]))
        if len(picked) > 60:
            table.append(L.muted(f"Newest 60 of {len(picked)} days shown. Totals cover the whole range.", 11))
        if not picked:
            table = [L.muted("No training recorded in this range.", 13)]
        blocks += [
            ranges,
            ft.Row([stat("Training days", len(picked)), stat("Total reps", tot_reps)], spacing=10),
            ft.Row([stat("Reps per day", f"{avg:.1f}"), stat("Best inhale", f"{best_mip:g}")], spacing=10),
            ft.Row([stat("Best exhale", f"{best_mep:g}")], spacing=10),
            L.card(ft.Column(table, spacing=6)),
        ]

    return L.page([
        L.header(patient["name"], "Consultation", back=lambda e: nav.clinic_home()),
        L.patient_tabs(patient, "consult"),
        L.text(note, 13, p.mip_color, bold=True) if note else ft.Container(height=0),
        L.card(ft.Column([L.muted("Access you have", 12)] + access, spacing=12)),
        *blocks,
    ])
