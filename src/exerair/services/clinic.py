import os

from exerair.core.storage import db, init_db

SCOPES = ("live", "weekly", "monthly", "yearly", "all")
TIME_SCOPES = ("weekly", "monthly", "yearly", "all")
DAYS = {"weekly": 7, "monthly": 30, "yearly": 365, "all": None}
RANK = {"weekly": 1, "monthly": 2, "yearly": 3, "all": 4}
LABELS = {
    "live": "Live training",
    "weekly": "Weekly data",
    "monthly": "Monthly data",
    "yearly": "Yearly data",
    "all": "All-time data",
}

_ready_for = None


def ensure():
    """Runs migrations once per database location (cheap to call from hot paths)."""
    global _ready_for
    key = os.environ.get("EXERAIR_DB_DIR", "")
    if _ready_for != key:
        init_db()
        _ready_for = key


# ---------------------------------------------------------------- accounts
def _brief(row) -> dict:
    keys = row.keys()
    name = row["name"] if "name" in keys and row["name"] else row["email"]
    return {"id": row["id"], "name": name, "email": row["email"]}


def user_brief(user_id: int):
    ensure()
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _brief(row) if row else None


def find_patient(email: str):
    ensure()
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", ((email or "").strip(),)).fetchone()
    return _brief(row) if row else None


def register_clinician(user_id: int, clinic_name: str) -> None:
    name = (clinic_name or "").strip()
    if not name:
        raise ValueError("Enter your clinic name")
    ensure()
    with db() as conn:
        conn.execute(
            "INSERT INTO clinicians (user_id, clinic_name) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET clinic_name = excluded.clinic_name",
            (user_id, name),
        )


def get_clinician(user_id: int):
    ensure()
    with db() as conn:
        row = conn.execute("SELECT user_id, clinic_name FROM clinicians WHERE user_id = ?", (user_id,)).fetchone()
    return {"user_id": row["user_id"], "clinic_name": row["clinic_name"]} if row else None


def is_clinician(user_id: int) -> bool:
    return get_clinician(user_id) is not None


# ---------------------------------------------------------------- requests and grants
def _latest(clinician_id: int, patient_id: int) -> dict:
    """Newest request per scope for one clinician/patient pair."""
    with db() as conn:
        rows = conn.execute(
            "SELECT id, scope, status FROM clinic_requests WHERE clinician_id = ? AND patient_id = ? ORDER BY id",
            (clinician_id, patient_id),
        ).fetchall()
    return {r["scope"]: {"id": r["id"], "status": r["status"]} for r in rows}


def status_map(clinician_id: int, patient_id: int) -> dict:
    """{scope: 'pending' | 'approved' | 'denied' | 'revoked'} for the newest request of each kind."""
    ensure()
    return {s: row["status"] for s, row in _latest(clinician_id, patient_id).items()}


def request_access(clinician_id: int, patient_email: str, scope: str) -> dict:
    """Clinic asks a patient (by email) for one kind of access. The patient still has to approve."""
    if scope not in SCOPES:
        raise ValueError("Unknown access type")
    ensure()
    if not is_clinician(clinician_id):
        raise PermissionError("Only clinic accounts can request access")
    patient = find_patient(patient_email)
    if patient is None:
        raise ValueError("No ExerAir account uses that email")
    if patient["id"] == clinician_id:
        raise ValueError("You can't request access to your own account")
    if is_clinician(patient["id"]):
        raise ValueError("That is a clinic account, not a patient")
    current = _latest(clinician_id, patient["id"])
    if scope in TIME_SCOPES:                       # already covered by an equal or wider approved range
        for s in TIME_SCOPES:
            row = current.get(s)
            if row and row["status"] == "approved" and RANK[s] >= RANK[scope]:
                return {"id": row["id"], "status": "approved", "created": False, "patient": patient}
    row = current.get(scope)
    if row and row["status"] in ("pending", "approved"):
        return {"id": row["id"], "status": row["status"], "created": False, "patient": patient}
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO clinic_requests (clinician_id, patient_id, scope) VALUES (?, ?, ?)",
            (clinician_id, patient["id"], scope),
        )
        rid = cur.lastrowid
    return {"id": rid, "status": "pending", "created": True, "patient": patient}


def patients_of(clinician_id: int) -> list:
    """Every patient this clinic has asked, with the newest status per access type."""
    ensure()
    with db() as conn:
        ids = [r["patient_id"] for r in conn.execute(
            "SELECT DISTINCT patient_id FROM clinic_requests WHERE clinician_id = ? ORDER BY patient_id", (clinician_id,)
        ).fetchall()]
    out = []
    for pid in ids:
        info = user_brief(pid)
        if info:
            info["scopes"] = {s: row["status"] for s, row in _latest(clinician_id, pid).items()}
            out.append(info)
    return out


def pending_for_patient(patient_id: int) -> list:
    ensure()
    with db() as conn:
        rows = conn.execute(
            "SELECT r.id, r.scope, r.created_at, r.clinician_id, c.clinic_name "
            "FROM clinic_requests r JOIN clinicians c ON c.user_id = r.clinician_id "
            "WHERE r.patient_id = ? AND r.status = 'pending' ORDER BY r.id",
            (patient_id,),
        ).fetchall()
    out = []
    for r in rows:
        who = user_brief(r["clinician_id"]) or {"name": "", "email": ""}
        out.append({
            "id": r["id"], "scope": r["scope"], "created_at": r["created_at"],
            "clinic_name": r["clinic_name"], "clinician_name": who["name"], "clinician_email": who["email"],
        })
    return out


def decide(request_id: int, patient_id: int, approve: bool) -> bool:
    """Only the patient the request is about can answer it."""
    ensure()
    with db() as conn:
        cur = conn.execute(
            "UPDATE clinic_requests SET status = ?, decided_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND patient_id = ? AND status = 'pending'",
            ("approved" if approve else "denied", request_id, patient_id),
        )
        return cur.rowcount == 1


def grants_of_patient(patient_id: int) -> list:
    ensure()
    with db() as conn:
        rows = conn.execute(
            "SELECT r.id, r.scope, r.decided_at, c.clinic_name FROM clinic_requests r "
            "JOIN clinicians c ON c.user_id = r.clinician_id "
            "WHERE r.patient_id = ? AND r.status = 'approved' ORDER BY r.id",
            (patient_id,),
        ).fetchall()
    return [{"id": r["id"], "scope": r["scope"], "decided_at": r["decided_at"], "clinic_name": r["clinic_name"]} for r in rows]


def revoke(request_id: int, patient_id: int) -> bool:
    ensure()
    with db() as conn:
        cur = conn.execute(
            "UPDATE clinic_requests SET status = 'revoked', decided_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND patient_id = ? AND status = 'approved'",
            (request_id, patient_id),
        )
        return cur.rowcount == 1


def granted_scopes(clinician_id: int, patient_id: int) -> set:
    ensure()
    return {s for s, row in _latest(clinician_id, patient_id).items() if row["status"] == "approved"}


def can_live(clinician_id: int, patient_id: int) -> bool:
    return "live" in granted_scopes(clinician_id, patient_id)


def time_access(clinician_id: int, patient_id: int):
    """(granted, days). days is None for all-time, otherwise the widest approved range in days."""
    granted = [s for s in granted_scopes(clinician_id, patient_id) if s in TIME_SCOPES]
    if not granted:
        return False, 0
    widest = max(granted, key=lambda s: RANK[s])
    return True, DAYS[widest]


# ---------------------------------------------------------------- access log
def log_access(clinician_id: int, patient_id: int, what: str) -> None:
    ensure()
    with db() as conn:
        conn.execute(
            "INSERT INTO clinic_access_log (clinician_id, patient_id, what) VALUES (?, ?, ?)",
            (clinician_id, patient_id, what),
        )


def access_log_for_patient(patient_id: int, limit: int = 20) -> list:
    ensure()
    with db() as conn:
        rows = conn.execute(
            "SELECT l.id, l.what, l.at, c.clinic_name FROM clinic_access_log l "
            "JOIN clinicians c ON c.user_id = l.clinician_id WHERE l.patient_id = ? "
            "ORDER BY l.id DESC LIMIT ?",
            (patient_id, limit),
        ).fetchall()
    return [{"what": r["what"], "at": r["at"], "clinic_name": r["clinic_name"]} for r in rows]


# ---------------------------------------------------------------- cancel / resend / remove
def cancel_request(clinician_id: int, patient_id: int, scope: str) -> bool:
    """Clinic takes back a request the patient has not answered yet."""
    ensure()
    with db() as conn:
        cur = conn.execute(
            "DELETE FROM clinic_requests "
            "WHERE clinician_id = ? AND patient_id = ? AND scope = ? AND status = 'pending'",
            (clinician_id, patient_id, scope),
        )
        return cur.rowcount > 0


def resend_request(clinician_id: int, patient_id: int, scope: str):
    """Sends a fresh request (new id, so the patient is notified again). None if already approved or never asked."""
    ensure()
    with db() as conn:
        row = conn.execute(
            "SELECT status FROM clinic_requests WHERE clinician_id = ? AND patient_id = ? AND scope = ? "
            "ORDER BY id DESC LIMIT 1",
            (clinician_id, patient_id, scope),
        ).fetchone()
        if row is None or row["status"] == "approved":
            return None
        conn.execute(
            "DELETE FROM clinic_requests "
            "WHERE clinician_id = ? AND patient_id = ? AND scope = ? AND status = 'pending'",
            (clinician_id, patient_id, scope),
        )
        cur = conn.execute(
            "INSERT INTO clinic_requests (clinician_id, patient_id, scope) VALUES (?, ?, ?)",
            (clinician_id, patient_id, scope),
        )
        return cur.lastrowid


def forget_patient(clinician_id: int, patient_id: int) -> int:
    """Clears everything for this patient that is not an active approval (waiting, denied, taken back)."""
    ensure()
    with db() as conn:
        cur = conn.execute(
            "DELETE FROM clinic_requests WHERE clinician_id = ? AND patient_id = ? "
            "AND status IN ('pending', 'denied', 'revoked')",
            (clinician_id, patient_id),
        )
        return cur.rowcount


def db_location() -> str:
    """Which database file this app is using (to spot two windows pointing at different files)."""
    try:
        ensure()
        with db() as conn:
            row = conn.execute("PRAGMA database_list").fetchone()
        return row["file"] if row and row["file"] else "(in memory)"
    except Exception as ex:
        return f"unknown ({ex})"
