"""Breath Blaster rules (no UI, no Flet). Same logic can run on the phone and on the ESP32-S3.

The run is one ladder of targets (cmH2O), shown as a row of monsters: previous | current | next.
Level 1 = tier T1 (5 15 35 55 75), Level 2 = tier T2 (90 120 150 175 190).
Starting on T1 continues into T2 after a prompt; starting on T2 stays on T2.

Every target: 2 tries, then RELAX (LEFT) for one bonus try.
Hit                  -> the row rotates right to the next target.
Fail everything      -> the row rotates left ONE target (consistency check): hit that one again,
                        then you get ONE last try at the target you missed.
Miss the last try (or fail the check, or fail the very first target) -> the monster eats you.

The result is an estimated max: halfway between the best target you hit below the failed one and
the failed one (hit 75, missed 90 -> ~82.5 cmH2O).

Simulation controls: UP = reached the target (fire), RIGHT = could not reach,
LEFT = relaxed breath done (bonus try). At the level prompt: UP = shift to Level 2, RIGHT = finish here.
"""
import random

_rng = random.Random()

TIERS = {
    "T1": (5, 15, 35, 55, 75),
    "T2": (90, 120, 150, 175, 190),
}
TRIES = 2                  # tries per target
FINAL_TRIES = 1            # the single try after a consistency check
ATTEMPT_SECONDS = 8.0      # time allowed per try
MISS_DAMAGE = 20
HIT_HEAL = 10
AMMO_SLOTS = TRIES + 1     # two normal tries plus one relax bonus


def failed_peak(target: float, floor: float = 0.0, last=None, rng=None) -> float:
    """A believable 'tried hard but did not make it' peak for a simulated miss (RIGHT key).

    Lands between 60% and 93% of the target (never below `floor`, e.g. the level already reached),
    always under the target, and noticeably different from the previous miss (`last`), so repeated
    misses look like a real person straining rather than one fixed number.
    """
    rng = rng or _rng
    hi = max(target * 0.93, 0.5)
    lo = min(max(target * 0.60, floor + 1.0), hi - 0.5)
    gap = max(1.0, target * 0.05)
    value = rng.uniform(lo, hi)
    for _ in range(12):
        if last is None or abs(value - last) >= gap:
            break
        value = rng.uniform(lo, hi)
    return max(0.5, min(value, target - 0.5))


def struggle_curve(target: float, peak: float, fade: bool = True, rng=None) -> list:
    """Frames (value, seconds) of a simulated failed breath, for the RIGHT key / D-pad.

    A breath is a jolt, not a slow climb: the reading shoots up in a few big uneven jumps, then
    jumps around a lot below the target (never settling on one number) while the patient pushes,
    hits `peak` once, and (if `fade`) collapses. About one second in all. Every value stays between
    0 and `peak`, and the highest one is exactly `peak`.
    """
    rng = rng or _rng
    frames = []
    steps = sorted(rng.uniform(0.15, 0.95) for _ in range(rng.randint(3, 4)))
    for f in steps:                                               # the jolt: big uneven jumps upward
        frames.append((peak * f, rng.uniform(0.03, 0.05)))
    hold = [peak * rng.uniform(0.5, 0.97) for _ in range(rng.randint(5, 8))]
    hold.insert(rng.randrange(1, len(hold)), peak)                # the best moment lands somewhere in the push
    for v in hold:                                                # pushing hard: the number swings a lot
        frames.append((v, rng.uniform(0.05, 0.08)))
    if fade:
        for f in (rng.uniform(0.3, 0.5), rng.uniform(0.05, 0.15), 0.0):   # breath runs out
            frames.append((peak * f, 0.04))
    else:
        frames.append((peak, 0.0))                                # calibration: end on the best value reached
    return frames


class Game:
    def __init__(self, tier: str = "T1", attempt_seconds: float = ATTEMPT_SECONDS, start_target=None):
        if tier not in TIERS:
            raise ValueError(f"unknown tier {tier!r}")
        names = ["T1", "T2"] if tier == "T1" else ["T2"]
        self.start_tier = tier
        self.ladder = [t for n in names for t in TIERS[n]]
        self.tier_of = [n for n in names for _ in TIERS[n]]
        self.total = len(self.ladder)
        self.attempt_seconds = attempt_seconds
        self.idx = self.ladder.index(start_target) if start_target in self.ladder else 0                 # position on the ladder
        self.mode = "normal"         # "normal" | "check" (replaying the previous target) | "final" (one last try)
        self._return_to = None       # ladder position to come back to after a consistency check
        self.ammo = TRIES
        self.bonus = False           # True while playing the relax-granted try
        self.phase = "aim"           # "aim" | "relax" | "prompt" | "eaten" | "won"
        self.time_left = attempt_seconds
        self.score = 0
        self.hits = 0
        self.steps_back = 0
        self.best = 0
        self.health = 100
        self.elapsed = 0.0
        self.hit_set = set()         # ladder positions hit at least once
        self.failed_at = None        # target (cmH2O) where the run ended in a failure

    # ---- read-only helpers ----
    @property
    def over(self) -> bool:
        return self.phase in ("eaten", "won")

    @property
    def target(self) -> int:
        return self.ladder[min(self.idx, self.total - 1)]

    @property
    def tier_name(self) -> str:
        return self.tier_of[min(self.idx, self.total - 1)]

    @property
    def level_no(self) -> int:
        return 1 if self.tier_name == "T1" else 2

    @property
    def level_pos(self) -> int:
        """1-based position inside the current level (tier)."""
        i = min(self.idx, self.total - 1)
        return sum(1 for k in range(i) if self.tier_of[k] == self.tier_of[i]) + 1

    @property
    def level_size(self) -> int:
        return self.tier_of.count(self.tier_name)

    @property
    def kills(self) -> int:
        return len(self.hit_set)

    @property
    def estimate(self):
        """Halfway between the best target hit below the failed one and the failed one."""
        if self.failed_at is None:
            return None
        below = [self.ladder[i] for i in self.hit_set if self.ladder[i] < self.failed_at]
        return ((max(below) if below else 0) + self.failed_at) / 2

    def slots(self):
        """(left, center, right) ladder positions of the three visible monsters; None = empty."""
        left = self.idx - 1 if self.idx > 0 else None
        right = self.idx + 1 if self.idx + 1 < self.total else None
        return left, min(self.idx, self.total - 1), right

    # ---- inputs: each returns an event name ----
    def fire(self) -> str:
        """UP: the user reached the target."""
        if self.phase != "aim":
            return "ignored"
        self.hits += 1
        self.best = max(self.best, self.target)
        self.hit_set.add(self.idx)
        self.score += self.target + int(self.time_left)
        self.health = min(100, self.health + HIT_HEAL)
        self.time_left = self.attempt_seconds
        if self.mode == "check":                      # consistent: back to the target that was missed
            self.idx = self._return_to
            self._return_to = None
            self.mode, self.ammo, self.bonus = "final", FINAL_TRIES, False
            return "recheck"
        self.mode, self.ammo, self.bonus = "normal", TRIES, False
        if self.idx + 1 >= self.total:
            self.phase = "won"
            return "win"
        self.idx += 1
        if self.tier_of[self.idx] != self.tier_of[self.idx - 1]:
            self.phase = "prompt"
            return "prompt"
        return "hit"

    def miss(self) -> str:
        """RIGHT (or the timer running out): the user could not reach the target."""
        if self.phase != "aim":
            return "ignored"
        self.ammo -= 1
        if self.mode == "final":                      # one shot only
            return self._eaten()
        if self.bonus:                                # the relax-granted try failed too
            if self.mode == "check" or self.idx == 0:
                return self._eaten()
            self._return_to = self.idx
            self.idx -= 1                             # the row rotates left: replay the previous target
            self.mode = "check"
            self.steps_back += 1
            self.ammo, self.bonus = TRIES, False
            self.time_left = self.attempt_seconds
            self.health = max(20, self.health - MISS_DAMAGE)
            return "back"
        self.health = max(20, self.health - MISS_DAMAGE)
        if self.ammo > 0:
            self.time_left = self.attempt_seconds
            return "retry"
        self.phase = "relax"
        return "need_relax"

    def _eaten(self) -> str:
        self.failed_at = self.target
        self.phase = "eaten"
        self.health = 0
        return "eaten"

    def relax(self) -> str:
        """LEFT: a relaxed breath earns one bonus try."""
        if self.phase != "relax":
            return "ignored"
        self.phase = "aim"
        self.ammo = 1
        self.bonus = True
        self.time_left = self.attempt_seconds
        return "bonus"

    def shift(self) -> str:
        """At the level prompt: carry on to the next level."""
        if self.phase != "prompt":
            return "ignored"
        self.phase = "aim"
        self.time_left = self.attempt_seconds
        return "shifted"

    def stop_here(self) -> str:
        """At the level prompt: finish the session now."""
        if self.phase != "prompt":
            return "ignored"
        self.phase = "won"
        return "finish"

    def tick(self, dt: float, paused: bool = False):
        """Advance the clock. Returns an event when the timer runs out, else None."""
        if self.over:
            return None
        self.elapsed += dt
        if paused or self.phase != "aim":
            return None
        self.time_left = max(0.0, self.time_left - dt)
        if self.time_left <= 0:
            return self.miss()
        return None

    def summary(self) -> dict:
        return {
            "tier": self.start_tier,
            "score": self.score,
            "hits": self.hits,
            "kills": self.kills,
            "best": self.best,
            "won": self.phase == "won",
            "seconds": int(self.elapsed),
            "steps_back": self.steps_back,
            "failed_at": self.failed_at,
            "estimate": self.estimate,
            "cleared_all": len(self.hit_set) >= self.total,
        }
