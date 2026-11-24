import json
import time

from exerair.core.storage import db
from exerair.services import clinic

STALE_SECONDS = 3.0         # no update for this long = the patient is not training right now
KEEP_EVENTS = 60


def publish(user_id: int, state: dict) -> None:
    """Patient app: latest training state. Never raises (training must not stop because of this)."""
    try:
        clinic.ensure()
        with db() as conn:
            conn.execute(
                "INSERT INTO live_state (user_id, updated, payload) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET updated = excluded.updated, payload = excluded.payload",
                (user_id, time.time(), json.dumps(state)),
            )
    except Exception:
        pass


def add_event(user_id: int, text: str) -> None:
    try:
        clinic.ensure()
        with db() as conn:
            conn.execute("INSERT INTO live_events (user_id, ts, text) VALUES (?, ?, ?)", (user_id, time.time(), text))
            conn.execute(
                "DELETE FROM live_events WHERE user_id = ? AND id <= "
                "(SELECT COALESCE(MAX(id), 0) - ? FROM live_events WHERE user_id = ?)",
                (user_id, KEEP_EVENTS, user_id),
            )
    except Exception:
        pass


def clear(user_id: int) -> None:
    """Patient left the training screen."""
    try:
        clinic.ensure()
        with db() as conn:
            conn.execute("DELETE FROM live_state WHERE user_id = ?", (user_id,))
            conn.execute("INSERT INTO live_events (user_id, ts, text) VALUES (?, ?, ?)", (user_id, time.time(), "Session ended"))
    except Exception:
        pass


def read(clinician_id: int, patient_id: int, after_event_id: int = 0) -> dict:
    """Clinic side: what the patient is doing right now. Needs an approved 'live' grant."""
    if not clinic.can_live(clinician_id, patient_id):
        raise PermissionError("The patient has not approved live access")
    with db() as conn:
        row = conn.execute("SELECT updated, payload FROM live_state WHERE user_id = ?", (patient_id,)).fetchone()
        events = conn.execute(
            "SELECT id, ts, text FROM live_events WHERE user_id = ? AND id > ? ORDER BY id",
            (patient_id, after_event_id),
        ).fetchall()
    state, age = None, None
    if row:
        age = max(0.0, time.time() - row["updated"])
        if age < STALE_SECONDS:
            state = json.loads(row["payload"])
    return {
        "live": state is not None,
        "state": state,
        "age": age,
        "events": [{"id": e["id"], "ts": e["ts"], "text": e["text"]} for e in events],
    }


def is_live(patient_id: int) -> bool:
    """Cheap check used for the TRAINING NOW badge (caller has already checked the grant)."""
    try:
        clinic.ensure()
        with db() as conn:
            row = conn.execute("SELECT updated FROM live_state WHERE user_id = ?", (patient_id,)).fetchone()
        return bool(row) and (time.time() - row["updated"]) < STALE_SECONDS
    except Exception:
        return False


def describe(ev: str, reached: int, now_target: int) -> str:
    """One readable line for the clinic's event feed."""
    return {
        "hit": f"Hit {reached} cmH2O",
        "kill": f"Hit {reached} cmH2O",
        "prompt": f"Hit {reached} cmH2O - level complete",
        "recheck": f"Hit {reached} again (consistent) - one last try at {now_target}",
        "shifted": "Shifted to the next level",
        "finish": "Finished at the level prompt",
        "win": f"Hit {reached} cmH2O - all targets cleared",
        "retry": f"Missed {reached} - trying again",
        "need_relax": f"Out of tries at {reached} - relaxing",
        "bonus": f"Relaxed - bonus try at {reached}",
        "back": f"Failed {reached} - stepping back to {now_target} (consistency check)",
        "eaten": f"Missed {reached} - run over",
    }.get(ev, ev)
