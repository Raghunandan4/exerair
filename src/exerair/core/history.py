import calendar
from dataclasses import dataclass
from datetime import date, timedelta

DAILY_GOAL_REPS = 30          # reps at target pressure, per mode, per day
MONTHLY_GOAL_DAYS = 20        # days with both rings closed
YEARLY_GOAL_DAYS = 200


@dataclass(frozen=True)
class SessionRec:
    day: date
    mode: str
    reps: int
    peak: float
    seconds: int


@dataclass
class DayStats:
    day: date
    mip_reps: int = 0
    mep_reps: int = 0
    mip_peak: float = 0.0
    mep_peak: float = 0.0
    seconds: int = 0
    sessions: int = 0

    @property
    def mip_hit(self) -> bool:
        return self.mip_reps >= DAILY_GOAL_REPS

    @property
    def mep_hit(self) -> bool:
        return self.mep_reps >= DAILY_GOAL_REPS

    @property
    def any_hit(self) -> bool:
        return self.mip_hit or self.mep_hit

    @property
    def both_hit(self) -> bool:
        return self.mip_hit and self.mep_hit

    @property
    def active(self) -> bool:
        return self.sessions > 0


def aggregate_days(sessions) -> dict:
    days = {}
    for s in sessions:
        d = days.setdefault(s.day, DayStats(s.day))
        if s.mode == "mip":
            d.mip_reps += s.reps
            d.mip_peak = max(d.mip_peak, s.peak)
        else:
            d.mep_reps += s.reps
            d.mep_peak = max(d.mep_peak, s.peak)
        d.seconds += s.seconds
        d.sessions += 1
    return days


def current_streak(days: dict, today: date, pred) -> int:
    d = today
    if not (d in days and pred(days[d])):
        d -= timedelta(days=1)
    n = 0
    while d in days and pred(days[d]):
        n += 1
        d -= timedelta(days=1)
    return n


def longest_streak(days: dict, pred) -> int:
    best = run = 0
    prev = None
    for d in sorted(days):
        if pred(days[d]):
            run = run + 1 if prev is not None and (d - prev).days == 1 else 1
            prev = d
            best = max(best, run)
        else:
            prev = None
            run = 0
    return best


@dataclass(frozen=True)
class Bucket:
    label: str
    tip: str
    start: date
    end: date
    mip: int
    mep: int
    goal: int
    mip_peak: float
    mep_peak: float
    goal_days: int
    mip_days: int
    mep_days: int
    days: int


def _bucket(label, tip, start, end, days_map) -> Bucket:
    mip = mep = hits = mip_hits = mep_hits = 0
    mp = ep = 0.0
    d = start
    while d <= end:
        s = days_map.get(d)
        if s:
            mip += s.mip_reps
            mep += s.mep_reps
            mp = max(mp, s.mip_peak)
            ep = max(ep, s.mep_peak)
            hits += 1 if s.both_hit else 0
            mip_hits += 1 if s.mip_hit else 0
            mep_hits += 1 if s.mep_hit else 0
        d += timedelta(days=1)
    n = (end - start).days + 1
    return Bucket(label, tip, start, end, mip, mep, DAILY_GOAL_REPS * n, mp, ep, hits, mip_hits, mep_hits, n)


def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, k: int) -> date:
    idx = d.year * 12 + (d.month - 1) + k
    return date(idx // 12, idx % 12 + 1, 1)


def _month_buckets(first, last, days_map, today, fmt):
    out = []
    m = first
    while m <= last:
        end = min(date(m.year, m.month, calendar.monthrange(m.year, m.month)[1]), today)
        out.append(_bucket(fmt(m), m.strftime("%b %Y"), m, end, days_map))
        m = add_months(m, 1)
    return out


def build_buckets(period: str, days_map: dict, today: date) -> list:
    if period == "week":
        return [
            _bucket((d := today - timedelta(days=i)).strftime("%a"), d.strftime("%a %b %d"), d, d, days_map)
            for i in range(6, -1, -1)
        ]
    if period == "month":
        return [
            _bucket(str((d := today - timedelta(days=i)).day), d.strftime("%a %b %d"), d, d, days_map)
            for i in range(29, -1, -1)
        ]
    last = month_start(today)
    if period == "year":
        return _month_buckets(add_months(last, -11), last, days_map, today, lambda m: m.strftime("%b"))
    first = month_start(min(days_map)) if days_map else last
    if (last.year - first.year) * 12 + last.month - first.month > 35:
        first = add_months(last, -35)
    return _month_buckets(first, last, days_map, today, lambda m: m.strftime("%b %y"))


@dataclass(frozen=True)
class Records:
    best_mip: float
    best_mip_day: date | None
    best_mep: float
    best_mep_day: date | None
    best_day_reps: int
    best_day: date | None
    longest_active: int
    longest_rings: int
    sessions: int
    total_reps: int
    seconds: int


def compute_records(days: dict) -> Records:
    bm = be = 0.0
    bmd = bed = bd = None
    bdr = 0
    for d, s in days.items():
        if s.mip_peak > bm:
            bm, bmd = s.mip_peak, d
        if s.mep_peak > be:
            be, bed = s.mep_peak, d
        reps = s.mip_reps + s.mep_reps
        if reps > bdr:
            bdr, bd = reps, d
    return Records(
        bm, bmd, be, bed, bdr, bd,
        longest_streak(days, lambda s: s.active),
        longest_streak(days, lambda s: s.both_hit),
        sum(s.sessions for s in days.values()),
        sum(s.mip_reps + s.mep_reps for s in days.values()),
        sum(s.seconds for s in days.values()),
    )


def goal_progress(days: dict, today: date):
    month = sum(1 for d, s in days.items() if d.year == today.year and d.month == today.month and s.both_hit)
    year = sum(1 for d, s in days.items() if d.year == today.year and s.both_hit)
    return month, year
