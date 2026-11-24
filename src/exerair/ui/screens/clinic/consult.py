from datetime import date, timedelta

import flet as ft

from exerair.services import clinic, history
from exerair.ui.screens.clinic.widgets import (
    DIMC, GOLD, GREEN, RED, TEXT, button, card, chip, patient_header, shell, t,
)


def _vals(s):
    return (
        getattr(s, "mip_reps", 0) or 0, getattr(s, "mip_peak", 0) or 0,
        getattr(s, "mep_reps", 0) or 0, getattr(s, "mep_peak", 0) or 0,
    )


def clinic_consult_view(nav, p, selected=None, note=""):
    cid, pid = nav.state.user.id, p["id"]
    statuses = clinic.status_map(cid, pid)
    granted_time = [s for s in clinic.TIME_SCOPES if statuses.get(s) == "approved"]
    if selected not in granted_time:
        selected = max(granted_time, key=lambda s: clinic.RANK[s]) if granted_time else None

    def request(scope):
        def handler(e):
            try:
                r = clinic.request_access(cid, p["email"], scope)
                msg = (
                    f"{clinic.LABELS[scope]}: already approved." if r["status"] == "approved"
                    else f"{clinic.LABELS[scope]}: request sent to {p['name']}." if r["created"]
                    else f"{clinic.LABELS[scope]}: still waiting for {p['name']}."
                )
            except Exception as ex:
                msg = str(ex)
            nav.clinic_consult(p, selected=selected, note=msg)
        return handler

    widest = max((clinic.RANK[s] for s in granted_time), default=0)
    access_rows = []
    for s in clinic.SCOPES:
        st = statuses.get(s)
        covered = s in clinic.TIME_SCOPES and st != "approved" and clinic.RANK[s] <= widest
        if st == "approved":
            tag = chip("approved", GREEN)
        elif covered:
            tag = chip("included in a wider range", DIMC)
        elif st == "pending":
            tag = chip("waiting for patient", GOLD)
        elif st in ("denied", "revoked"):
            tag = chip(st, RED)
        else:
            tag = chip("not requested", DIMC)
        can_ask = st not in ("approved", "pending") and not covered
        access_rows.append(
            ft.Row(
                [t(clinic.LABELS[s], 14, TEXT, True), tag, ft.Container(expand=True),
                 button("Ask again" if st in ("denied", "revoked") else "Request", request(s), enabled=can_ask)],
                vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=10,
            )
        )

    data_block = [t("No training data is approved yet. Request weekly, monthly, yearly or all-time data above.", 13, DIMC)]
    if selected:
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
            return card(ft.Column([t(label, 11, DIMC), t(value, 20, GOLD, True)], spacing=2), expand=1)

        head = ft.Row(
            [t("Range", 12, DIMC)] + [
                button(clinic.LABELS[s], lambda e, s=s: nav.clinic_consult(p, selected=s), primary=s == selected)
                for s in granted_time
            ],
            spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER, wrap=True,
        )
        stats = ft.Row(
            [stat("Training days", len(picked)), stat("Total reps", tot_reps), stat("Reps per day", f"{avg:.1f}"),
             stat("Best inhale peak", f"{best_mip:g}"), stat("Best exhale peak", f"{best_mep:g}")],
            spacing=10, wrap=True,
        )

        def row(cells, header=False):
            color = DIMC if header else TEXT
            return ft.Row([t(c, 12, color, header, width=w) for c, w in zip(cells, (120, 90, 100, 90, 100))], spacing=6)

        table = [row(["Date", "Inhale reps", "Inhale peak", "Exhale reps", "Exhale peak"], True)]
        for d, s in picked[:90]:
            v = _vals(s)
            table.append(row([d.isoformat(), v[0], f"{v[1]:g}", v[2], f"{v[3]:g}"]))
        if len(picked) > 90:
            table.append(t(f"Showing the newest 90 of {len(picked)} days. Totals above cover the whole range.", 11, DIMC))
        if not picked:
            table = [t("No training recorded in this range.", 13, DIMC)]
        data_block = [head, stats, card(ft.Column(table, spacing=4))]

    return shell(ft.Column(
        [
            patient_header(nav, p, "consult"),
            t("Consultation", 18, TEXT, True),
            t(note, 12, GOLD),
            card(ft.Column([t("Access you have", 12, DIMC)] + access_rows, spacing=10)),
            *data_block,
        ],
        spacing=14, scroll=ft.ScrollMode.AUTO, expand=True,
    ))
