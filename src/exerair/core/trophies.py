from dataclasses import dataclass
from datetime import date

TIER_POINTS = {"bronze": 15, "silver": 30, "gold": 90, "platinum": 180}
TIER_ORDER = ["platinum", "gold", "silver", "bronze"]
UNITS = {
    "sessions": "sessions", "reps": "reps", "goal_days": "days", "both_days": "days",
    "active_streak": "days", "ring_streak": "days", "month_days": "days", "peak": "cmH\u2082O",
}


@dataclass(frozen=True)
class Trophy:
    key: str
    name: str
    desc: str
    tier: str
    metric: str
    target: int


TROPHIES = (
    Trophy("first_breath", "First Breath", "Complete your first session", "bronze", "sessions", 1),
    Trophy("on_target", "On Target", "Hit a daily rep goal", "bronze", "goal_days", 1),
    Trophy("double_ring", "Double Ring", "Close both rings in one day", "bronze", "both_days", 1),
    Trophy("warming_up", "Warming Up", "Train 3 days in a row", "bronze", "active_streak", 3),
    Trophy("pressure_1", "Pressure Pro I", "Reach a 50 cmH\u2082O peak", "bronze", "peak", 50),
    Trophy("week_warrior", "Week Warrior", "Train 7 days in a row", "silver", "active_streak", 7),
    Trophy("rep_machine", "Rep Machine", "Complete 500 reps", "silver", "reps", 500),
    Trophy("pressure_2", "Pressure Pro II", "Reach a 75 cmH\u2082O peak", "silver", "peak", 75),
    Trophy("perfect_week", "Perfect Week", "Close both rings 7 days in a row", "silver", "ring_streak", 7),
    Trophy("iron_lungs", "Iron Lungs", "Train 30 days in a row", "gold", "active_streak", 30),
    Trophy("rep_legend", "Rep Legend", "Complete 5,000 reps", "gold", "reps", 5000),
    Trophy("pressure_3", "Pressure Pro III", "Reach a 100 cmH\u2082O peak", "gold", "peak", 100),
    Trophy("monthly_master", "Monthly Master", "Close both rings on 20 days in one month", "gold", "month_days", 20),
    Trophy("breath_master", "Breath Master", "Unlock every other trophy", "platinum", "all", 0),
)


@dataclass(frozen=True)
class TrophyState:
    trophy: Trophy
    unlocked_on: date | None
    value: float
    progress: float


@dataclass(frozen=True)
class TrophySummary:
    counts: dict
    points: int
    level: int
    unlocked: int
    total: int
    latest: TrophyState | None
    next_up: TrophyState | None


def evaluate(days: dict) -> list:
    best = {m: 0.0 for m in UNITS}
    when = {t.key: None for t in TROPHIES}
    prev = None
    prev_both = False
    run_active = run_ring = 0
    sessions = reps = goal_days = both_days = 0
    peak = 0.0
    month_count = {}

    for d in sorted(days):
        s = days[d]
        consecutive = prev is not None and (d - prev).days == 1
        run_active = run_active + 1 if consecutive else 1
        run_ring = (run_ring + 1 if (consecutive and prev_both) else 1) if s.both_hit else 0
        prev, prev_both = d, s.both_hit
        sessions += s.sessions
        reps += s.mip_reps + s.mep_reps
        goal_days += 1 if s.any_hit else 0
        both_days += 1 if s.both_hit else 0
        peak = max(peak, s.mip_peak, s.mep_peak)
        key = (d.year, d.month)
        if s.both_hit:
            month_count[key] = month_count.get(key, 0) + 1
        cur = {
            "sessions": sessions, "reps": reps, "goal_days": goal_days, "both_days": both_days,
            "active_streak": run_active, "ring_streak": run_ring, "peak": peak,
            "month_days": month_count.get(key, 0),
        }
        for m, v in cur.items():
            best[m] = max(best[m], v)
        for t in TROPHIES:
            if t.metric in cur and when[t.key] is None and cur[t.metric] >= t.target:
                when[t.key] = d

    states = []
    for t in TROPHIES:
        if t.metric == "all":
            continue
        value = best[t.metric]
        states.append(TrophyState(t, when[t.key], value, min(1.0, value / t.target)))

    got = [s for s in states if s.unlocked_on]
    plat = next(t for t in TROPHIES if t.metric == "all")
    all_done = len(got) == len(states)
    plat_state = TrophyState(
        plat,
        max(s.unlocked_on for s in got) if all_done else None,
        len(got),
        len(got) / len(states),
    )
    return states + [plat_state]


def summarize(states: list) -> TrophySummary:
    counts = {t: 0 for t in TIER_ORDER}
    points = 0
    for s in states:
        if s.unlocked_on:
            counts[s.trophy.tier] += 1
            points += TIER_POINTS[s.trophy.tier]
    unlocked = [s for s in states if s.unlocked_on]
    latest = max(
        unlocked,
        key=lambda s: (s.unlocked_on, -TIER_ORDER.index(s.trophy.tier)),
        default=None,
    )
    locked = [s for s in states if not s.unlocked_on and s.trophy.metric != "all"]
    if not locked:
        locked = [s for s in states if not s.unlocked_on]
    next_up = max(locked, key=lambda s: s.progress, default=None)
    return TrophySummary(counts, points, 1 + points // 100, len(unlocked), len(states), latest, next_up)
