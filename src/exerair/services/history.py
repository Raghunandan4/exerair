import random
from dataclasses import dataclass
from datetime import date, timedelta

from exerair.core import history as H
from exerair.core import trophies as T
from exerair.core.storage import db, init_db
from exerair.core.targets import DailyProgress


def load_days(user_id: int) -> dict:
    init_db()
    with db() as conn:
        rows = conn.execute(
            "SELECT day, mode, reps, peak_cmh2o, seconds FROM sessions WHERE user_id = ?",
            (user_id,),
        ).fetchall()
    return H.aggregate_days(
        [
            H.SessionRec(date.fromisoformat(r["day"]), r["mode"], r["reps"], r["peak_cmh2o"], r["seconds"])
            for r in rows
        ]
    )


def add_session(user_id: int, mode: str, reps: int, peak: float, seconds: int, day: date | None = None):
    init_db()
    with db() as conn:
        conn.execute(
            "INSERT INTO sessions (user_id, day, mode, reps, peak_cmh2o, seconds) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, (day or date.today()).isoformat(), mode, reps, peak, seconds),
        )


def today_progress(user) -> DailyProgress:
    days = load_days(user.id)
    today = date.today()
    s = days.get(today)
    rec = H.compute_records(days)
    return DailyProgress(
        mip_pct=(s.mip_reps if s else 0) / H.DAILY_GOAL_REPS,
        mep_pct=(s.mep_reps if s else 0) / H.DAILY_GOAL_REPS,
        best_mip=int(rec.best_mip),
        best_mep=int(rec.best_mep),
        streak_days=H.current_streak(days, today, lambda x: x.active),
    )


@dataclass(frozen=True)
class HistoryData:
    buckets: list
    records: H.Records
    month_days: int
    year_days: int


def get_history(user_id: int, period: str) -> HistoryData:
    days = load_days(user_id)
    today = date.today()
    month, year = H.goal_progress(days, today)
    return HistoryData(H.build_buckets(period, days, today), H.compute_records(days), month, year)


def trophy_states(user_id: int) -> list:
    return T.evaluate(load_days(user_id))


def trophy_summary(user_id: int) -> T.TrophySummary:
    return T.summarize(trophy_states(user_id))


def sync_trophies(user_id: int) -> list:
    """Stores newly unlocked trophies and returns them (for the popup)."""
    states = trophy_states(user_id)
    with db() as conn:
        have = {
            r["trophy_key"]
            for r in conn.execute("SELECT trophy_key FROM user_trophies WHERE user_id = ?", (user_id,))
        }
        new = [s for s in states if s.unlocked_on and s.trophy.key not in have]
        conn.executemany(
            "INSERT OR IGNORE INTO user_trophies (user_id, trophy_key, unlocked_on) VALUES (?, ?, ?)",
            [(user_id, s.trophy.key, s.unlocked_on.isoformat()) for s in new],
        )
    return new


def seed_demo_history(user_id: int, days: int = 400, seed: int | None = None) -> int:
    """DEV ONLY: replaces this user's sessions with simulated training."""
    init_db()
    rng = random.Random(user_id if seed is None else seed)
    today = date.today()
    rows = []
    for i in range(days - 1, -1, -1):
        d = today - timedelta(days=i)
        progress = (days - i) / days
        if i != 0 and rng.random() > 0.55 + 0.35 * progress:
            continue
        for mode, base in (("mip", 38), ("mep", 52)):
            if i != 0 and rng.random() < 0.12:
                continue
            total = max(8, min(55, int(rng.gauss(24 + 12 * progress, 7))))
            if i == 0:
                total = rng.randint(14, 34)
            parts = 1 if total < 25 else 2
            for k in range(parts):
                reps = total // parts + (total % parts if k == 0 else 0)
                peak = round(base + 55 * progress + rng.uniform(-6, 8), 1)
                rows.append((user_id, d.isoformat(), mode, reps, peak, reps * 6))
    with db() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM user_trophies WHERE user_id = ?", (user_id,))
        conn.executemany(
            "INSERT INTO sessions (user_id, day, mode, reps, peak_cmh2o, seconds) VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )
    return len(rows)


@dataclass(frozen=True)
class Highlight:
    kind: str      # "last" | "best" | "today" | "trophy" | "streak"
    title: str
    value: str
    sub: str


def last_session(user_id: int, mode: str):
    init_db()
    with db() as conn:
        r = conn.execute(
            "SELECT day, reps, peak_cmh2o FROM sessions WHERE user_id = ? AND mode = ? "
            "ORDER BY day DESC, id DESC LIMIT 1",
            (user_id, mode),
        ).fetchone()
    return None if r is None else (date.fromisoformat(r["day"]), r["reps"], r["peak_cmh2o"])


def target_cmh2o(user, mode: str):
    """70% of the user's best peak for this mode, or None if there is no history yet."""
    rec = H.compute_records(load_days(user.id))
    best = rec.best_mip if mode == "mip" else rec.best_mep
    return round(best * 0.7) if best else None


def intro_highlights(user, mode: str) -> list:
    days = load_days(user.id)
    today = date.today()
    rec = H.compute_records(days)
    name = "inhale" if mode == "mip" else "exhale"
    out = []

    last = last_session(user.id, mode)
    if last:
        d, reps, peak = last
        out.append(Highlight("last", f"Last {name} session", f"{reps} reps", f"Peak {peak:.0f} cmH\u2082O \u00b7 {d:%b %d}"))
    else:
        out.append(Highlight("last", f"Last {name} session", "No sessions yet", "Today sets the first one"))

    best = rec.best_mip if mode == "mip" else rec.best_mep
    best_day = rec.best_mip_day if mode == "mip" else rec.best_mep_day
    if best:
        out.append(Highlight("best", "Personal best", f"{best:.0f} cmH\u2082O", f"{best_day:%b %d, %Y}"))
    else:
        out.append(Highlight("best", "Personal best", "-", "Your first session sets it"))

    s = days.get(today)
    reps = (s.mip_reps if mode == "mip" else s.mep_reps) if s else 0
    pct = min(100, int(100 * reps / H.DAILY_GOAL_REPS))
    out.append(Highlight("today", "Today", f"{reps} / {H.DAILY_GOAL_REPS} reps", f"{pct}% of your daily goal"))

    summary = T.summarize(T.evaluate(days))
    if summary.latest:
        L = summary.latest
        out.append(
            Highlight("trophy", "Latest trophy", L.trophy.name, f"{L.trophy.tier.title()} \u00b7 {L.unlocked_on:%b %d}")
        )
    else:
        n = H.current_streak(days, today, lambda x: x.active)
        out.append(Highlight("streak", "Training streak", f"{n} days", "Keep it going"))
    return out
