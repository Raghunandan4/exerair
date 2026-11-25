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


# ---------------------------------------------------------------- presence, search, patient-started sharing
import time as _time

PRESENCE_SECONDS = 15
_extra_ready = set()


def _extra() -> None:
    """Two small tables of our own, created on first use (no migration needed)."""
    key = db_location()
    if key in _extra_ready:
        return
    with db() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS clinic_presence (user_id INTEGER PRIMARY KEY, last_seen REAL NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS clinic_links ("
            " clinician_id INTEGER NOT NULL, patient_id INTEGER NOT NULL,"
            " created_at REAL NOT NULL, seen INTEGER NOT NULL DEFAULT 0,"
            " PRIMARY KEY (clinician_id, patient_id))"
        )
    _extra_ready.add(key)


def heartbeat(clinician_id: int) -> None:
    """A signed-in clinic calls this every couple of seconds; patients see it as 'online'."""
    _extra()
    with db() as conn:
        conn.execute(
            "INSERT INTO clinic_presence (user_id, last_seen) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET last_seen = excluded.last_seen",
            (clinician_id, _time.time()),
        )


def is_online(clinician_id: int) -> bool:
    _extra()
    with db() as conn:
        row = conn.execute("SELECT last_seen FROM clinic_presence WHERE user_id = ?", (clinician_id,)).fetchone()
    return row is not None and _time.time() - row["last_seen"] < PRESENCE_SECONDS


def search_clinics(patient_id: int, query: str = "", limit: int = 20) -> list:
    """Clinics matching the text (name, clinician or email), online ones first, with what this patient already shares."""
    ensure()
    _extra()
    like = f"%{(query or '').strip().lower()}%"
    now = _time.time()
    out = []
    with db() as conn:
        rows = conn.execute(
            "SELECT c.user_id AS id, c.clinic_name AS clinic_name, u.name AS name, u.email AS email "
            "FROM clinicians c JOIN users u ON u.id = c.user_id "
            "WHERE lower(c.clinic_name) LIKE ? OR lower(u.email) LIKE ? OR lower(u.name) LIKE ? "
            "ORDER BY lower(c.clinic_name)",
            (like, like, like),
        ).fetchall()
        for r in rows:
            seen = conn.execute("SELECT last_seen FROM clinic_presence WHERE user_id = ?", (r["id"],)).fetchone()
            scopes = {
                x["scope"]: x["status"]
                for x in conn.execute(
                    "SELECT scope, status FROM clinic_requests WHERE clinician_id = ? AND patient_id = ? ORDER BY id",
                    (r["id"], patient_id),
                )
            }
            out.append({
                "id": r["id"], "clinic_name": r["clinic_name"], "name": r["name"], "email": r["email"],
                "online": seen is not None and now - seen["last_seen"] < PRESENCE_SECONDS,
                "scopes": scopes,
            })
    out.sort(key=lambda c: (not c["online"], c["clinic_name"].lower()))
    return out[:limit]


def share_with_clinic(patient_id: int, clinician_id: int, scopes) -> list:
    """The patient connects to a clinic on their own. The chosen things are approved right away, and anything
    shared before but not picked this time is switched off."""
    chosen = [s for s in SCOPES if s in set(scopes)]
    if not chosen:
        raise ValueError("Pick at least one thing to share")
    ensure()
    _extra()
    changed = False
    now = _time.time()
    with db() as conn:
        if conn.execute("SELECT 1 FROM clinicians WHERE user_id = ?", (clinician_id,)).fetchone() is None:
            raise ValueError("That clinic does not exist any more")
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(clinic_requests)")}
        stamp = ", decided_at = CURRENT_TIMESTAMP" if "decided_at" in cols else ""
        for scope in chosen:
            row = conn.execute(
                "SELECT id, status FROM clinic_requests WHERE clinician_id = ? AND patient_id = ? AND scope = ? "
                "ORDER BY id DESC LIMIT 1",
                (clinician_id, patient_id, scope),
            ).fetchone()
            if row is None:
                cur = conn.execute(
                    "INSERT INTO clinic_requests (clinician_id, patient_id, scope, status) VALUES (?, ?, ?, 'approved')",
                    (clinician_id, patient_id, scope),
                )
                if stamp:
                    conn.execute("UPDATE clinic_requests SET decided_at = CURRENT_TIMESTAMP WHERE id = ?", (cur.lastrowid,))
                changed = True
            elif row["status"] != "approved":
                conn.execute(f"UPDATE clinic_requests SET status = 'approved'{stamp} WHERE id = ?", (row["id"],))
                changed = True
        marks = ",".join("?" for _ in chosen)
        cur = conn.execute(
            f"UPDATE clinic_requests SET status = 'revoked'{stamp} WHERE clinician_id = ? AND patient_id = ? "
            f"AND status = 'approved' AND scope NOT IN ({marks})",
            (clinician_id, patient_id, *chosen),
        )
        changed = changed or cur.rowcount > 0
        link = conn.execute(
            "SELECT 1 FROM clinic_links WHERE clinician_id = ? AND patient_id = ?", (clinician_id, patient_id)
        ).fetchone()
        if link is None:
            conn.execute(
                "INSERT INTO clinic_links (clinician_id, patient_id, created_at, seen) VALUES (?, ?, ?, 0)",
                (clinician_id, patient_id, now),
            )
        elif changed:
            conn.execute(
                "UPDATE clinic_links SET seen = 0, created_at = ? WHERE clinician_id = ? AND patient_id = ?",
                (now, clinician_id, patient_id),
            )
    return chosen


def stop_sharing(patient_id: int, clinician_id: int) -> int:
    """The patient switches everything off for this clinic."""
    ensure()
    with db() as conn:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(clinic_requests)")}
        stamp = ", decided_at = CURRENT_TIMESTAMP" if "decided_at" in cols else ""
        cur = conn.execute(
            f"UPDATE clinic_requests SET status = 'revoked'{stamp} WHERE clinician_id = ? AND patient_id = ? "
            "AND status IN ('approved', 'pending')",
            (clinician_id, patient_id),
        )
        return cur.rowcount


def unseen_links(clinician_id: int) -> list:
    """Patients who connected to this clinic themselves and have not been opened yet."""
    _extra()
    with db() as conn:
        rows = conn.execute(
            "SELECT l.patient_id AS patient_id, u.name AS name, u.email AS email "
            "FROM clinic_links l JOIN users u ON u.id = l.patient_id "
            "WHERE l.clinician_id = ? AND l.seen = 0 ORDER BY l.created_at",
            (clinician_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def unseen_ids(clinician_id: int) -> set:
    return {r["patient_id"] for r in unseen_links(clinician_id)}


def mark_links_seen(clinician_id: int, patient_id=None) -> None:
    _extra()
    with db() as conn:
        if patient_id is None:
            conn.execute("UPDATE clinic_links SET seen = 1 WHERE clinician_id = ?", (clinician_id,))
        else:
            conn.execute(
                "UPDATE clinic_links SET seen = 1 WHERE clinician_id = ? AND patient_id = ?", (clinician_id, patient_id)
            )
