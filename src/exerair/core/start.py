"""Where a game starts, given a measured or remembered maximum. No UI, no Flet."""
from exerair.core.game import TIERS

LADDER = tuple(TIERS["T1"]) + tuple(TIERS["T2"])


def start_for(max_cmh2o: float):
    """(tier, first target) for a person whose maximum is `max_cmh2o`.

    The game starts one step below the highest target they can reach, as a warm-up.
    A max of 82 starts at 55; a max of 130 starts at 90 on the second level; below 5 starts at 5.
    """
    reachable = [i for i, t in enumerate(LADDER) if t <= max_cmh2o]
    i = max(0, (reachable[-1] if reachable else 0) - 1)
    target = LADDER[i]
    return ("T2" if target in TIERS["T2"] else "T1"), target
