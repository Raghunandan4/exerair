from dataclasses import dataclass
from datetime import datetime

from exerair.core.storage import db, init_db
from exerair.services.clinics import Contact, get_contact

TOPICS = (
    ("breathing", "Breathing difficulty"),
    ("plan", "Training plan"),
    ("device", "Device issue"),
    ("discomfort", "Pain or discomfort"),
    ("progress", "Progress review"),
    ("other", "Something else"),
)
SCOPES = (
    ("mip", "Inhale (MIP) results", "Peak pressures and reps"),
    ("mep", "Exhale (MEP) results", "Peak pressures and reps"),
    ("history", "Session history", "Charts and daily totals"),
    ("goals", "Daily goals & streak", "Rings, streaks and goals"),
    ("trophies", "Trophies", "Milestones you have unlocked"),
    ("profile", "Age group, height & weight", "From your profile"),
)
RANGES = (("7d", "Last 7 days"), ("30d", "Last 30 days"), ("1y", "Last 12 months"), ("all", "All time"))
METHODS = ("chat", "voice", "video")

TOPIC_LABEL = dict(TOPICS)
SCOPE_LABEL = {k: label for k, label, _ in SCOPES}
RANGE_LABEL = dict(RANGES)


class ConsultError(Exception):
    pass


@dataclass(frozen=True)
class Share:
    id: int
    user_id: int
    contact_id: str
    method: str
    topics: tuple
    scopes: tuple
    range_key: str
    note: str
    created_at: str
    revoked_at: str | None


def _row(r) -> Share:
    split = lambda text: tuple(x for x in text.split(",") if x)
    return Share(
        r["id"], r["user_id"], r["contact_id"], r["method"], split(r["topics"]), split(r["scopes"]),
        r["range_key"], r["note"], r["created_at"], r["revoked_at"],
    )


def create_share(user_id, contact_id, method, topics, scopes, range_key, note="") -> Share:
    init_db()
    try:
        get_contact(contact_id)
    except KeyError:
        raise ConsultError("Unknown contact.")
    if method not in METHODS:
        raise ConsultError("Unknown contact method.")
    topics, scopes = list(topics), list(scopes)
    if any(t not in TOPIC_LABEL for t in topics) or any(s not in SCOPE_LABEL for s in scopes):
        raise ConsultError("Invalid topic or data type.")
    if range_key not in RANGE_LABEL:
        raise ConsultError("Invalid time range.")
    note = (note or "").strip()
    if not topics and not note:
        raise ConsultError("Pick at least one topic or add a note.")
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO consult_shares (user_id, contact_id, method, topics, scopes, range_key, note) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (user_id, contact_id, method, ",".join(topics), ",".join(scopes), range_key, note),
        )
        row = conn.execute("SELECT * FROM consult_shares WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _row(row)


def get_share(user_id: int, share_id: int) -> Share | None:
    init_db()
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM consult_shares WHERE id = ? AND user_id = ?", (share_id, user_id)
        ).fetchone()
    return _row(row) if row else None


def list_active_shares(user_id: int) -> list:
    init_db()
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM consult_shares WHERE user_id = ? AND revoked_at IS NULL ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [_row(r) for r in rows]


def revoke_share(user_id: int, share_id: int) -> bool:
    init_db()
    with db() as conn:
        n = conn.execute(
            "UPDATE consult_shares SET revoked_at = CURRENT_TIMESTAMP "
            "WHERE id = ? AND user_id = ? AND revoked_at IS NULL",
            (share_id, user_id),
        ).rowcount
    return n > 0


def describe_share(share: Share) -> str:
    if share.scopes:
        what = ", ".join(SCOPE_LABEL[s] for s in share.scopes)
        return f"{what}  \u00b7  {RANGE_LABEL[share.range_key]}"
    return "No health data shared"


def describe_topics(share: Share) -> str:
    return ", ".join(TOPIC_LABEL[t] for t in share.topics) if share.topics else "General question"


# ---------------- in-memory chat (demo) ----------------

@dataclass
class ChatMsg:
    sender: str      # "me" | "them" | "system"
    text: str
    at: datetime


_CHATS: dict = {}
_ANNOUNCED: set = set()


def chat_history(user_id: int, contact_id: str) -> list:
    return _CHATS.setdefault((user_id, contact_id), [])


def add_message(user_id: int, contact_id: str, sender: str, text: str) -> ChatMsg:
    msg = ChatMsg(sender, text, datetime.now())
    chat_history(user_id, contact_id).append(msg)
    return msg


def announce_share(user_id: int, contact_id: str, share: Share) -> bool:
    """Adds the 'you shared...' note once per share. Returns True if it was added."""
    key = (user_id, share.id)
    if key in _ANNOUNCED:
        return False
    _ANNOUNCED.add(key)
    add_message(
        user_id, contact_id, "system",
        f"You shared: {describe_share(share)}\nTopics: {describe_topics(share)}",
    )
    return True


def contact_reply(contact: Contact, text: str) -> str:
    t = text.lower()
    if any(w in t for w in ("pain", "hurt", "dizzy", "chest", "faint")):
        return ("I'm sorry you're feeling that. If it is severe or sudden, please call 911 right away. "
                "Otherwise I will review your readings and we can talk it through.")
    if any(w in t for w in ("thank", "thanks")):
        return "You're very welcome. Message me any time."
    if any(w in t for w in ("goal", "target", "reps")):
        return "We can adjust your daily goal together once I have looked at your last few weeks."
    return "Thanks for the message. I'll review what you shared and get back to you shortly."
