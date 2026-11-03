import random
from dataclasses import dataclass


@dataclass(frozen=True)
class DailyProgress:
    mip_pct: float       # 0..1+ of today's inhale target
    mep_pct: float
    best_mip: int        # cmH2O
    best_mep: int
    streak_days: int


def today_progress(user) -> DailyProgress:
    """MOCK data, stable per user. Replaced by real session data later."""
    r = random.Random(user.id)
    return DailyProgress(
        mip_pct=round(r.uniform(0.35, 1.0), 2),
        mep_pct=round(r.uniform(0.2, 0.9), 2),
        best_mip=r.randint(45, 90),
        best_mep=r.randint(50, 110),
        streak_days=r.randint(1, 9),
    )
