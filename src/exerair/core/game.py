"""Breath Blaster rules (no UI, no Flet). Same logic can run on the phone and on the ESP32-S3.

Level track: the screen shows three monsters (previous | current | next).
Hit            -> the row rotates right: the next level comes in front of the gun.
Miss, relax, miss again -> the row rotates left: you replay the previous level.
Failing on level 1 (nothing behind you) gets you eaten.

Manual level tiers (cmH2O targets, one per rep, repeating for every monster):
    T1: 5 15 35 55 75
    T2: 90 120 150 175 190

Simulation controls: UP = reached the target (fire), RIGHT = could not reach,
LEFT = relaxed breath done (bonus try).
"""

TIERS = {
    "T1": (5, 15, 35, 55, 75),
    "T2": (90, 120, 150, 175, 190),
}
TRIES = 2                  # tries per target
ATTEMPT_SECONDS = 8.0      # time allowed per try
REPS_PER_MONSTER = 5       # levels per monster colour
MONSTERS_PER_RUN = 3
KILL_BONUS = 50            # paid once per monster, even if you step back and clear it again
MISS_DAMAGE = 20
HIT_HEAL = 10
AMMO_SLOTS = TRIES + 1     # two normal tries plus one relax bonus
EATEN_AT_START = True      # failing the bonus try on level 1 ends the run


class Game:
    def __init__(self, tier: str = "T1", monsters: int = MONSTERS_PER_RUN, attempt_seconds: float = ATTEMPT_SECONDS):
        if tier not in TIERS:
            raise ValueError(f"unknown tier {tier!r}")
        self.tier = tier
        self.targets = TIERS[tier]
        self.monsters = monsters
        self.attempt_seconds = attempt_seconds
        self.total_levels = REPS_PER_MONSTER * monsters
        self.level = 0             # 0-based position on the track
        self.furthest = 0          # highest level reached so far
        self.ammo = TRIES          # tries left for the current target
        self.bonus = False         # True while playing the relax-granted final try
        self.phase = "aim"         # "aim" | "relax" | "eaten" | "won"
        self.time_left = attempt_seconds
        self.score = 0
        self.hits = 0
        self.steps_back = 0
        self.best = 0
        self.health = 100
        self.elapsed = 0.0
        self._paid = set()         # milestone levels whose kill bonus was already paid

    # ---- read-only helpers ----
    @property
    def over(self) -> bool:
        return self.phase in ("eaten", "won")

    @property
    def rep(self) -> int:
        return self.level % REPS_PER_MONSTER

    @property
    def kills(self) -> int:
        """Monsters fully cleared (best progress, so stepping back does not erase them)."""
        return min(self.furthest // REPS_PER_MONSTER, self.monsters)

    @property
    def target(self) -> int:
        return self.targets[self.rep]

    @property
    def monster_number(self) -> int:
        return min(self.level // REPS_PER_MONSTER + 1, self.monsters)

    def slots(self):
        """(left, center, right) level indices of the three visible monsters; None = empty."""
        left = self.level - 1 if self.level > 0 else None
        right = self.level + 1 if self.level + 1 < self.total_levels else None
        return left, min(self.level, self.total_levels - 1), right

    # ---- inputs: each returns an event name ----
    def fire(self) -> str:
        """UP: the user reached the target. The row rotates right."""
        if self.phase != "aim":
            return "ignored"
        self.hits += 1
        self.best = max(self.best, self.target)
        self.score += self.target + int(self.time_left)
        self.health = min(100, self.health + HIT_HEAL)
        self.level += 1
        self.furthest = max(self.furthest, self.level)
        self.ammo, self.bonus = TRIES, False
        self.time_left = self.attempt_seconds
        milestone = self.level % REPS_PER_MONSTER == 0
        if milestone and self.level not in self._paid:
            self._paid.add(self.level)
            self.score += KILL_BONUS
        if self.level >= self.total_levels:
            self.phase = "won"
            return "win"
        return "kill" if milestone else "hit"

    def miss(self) -> str:
        """RIGHT (or the timer running out): the user could not reach the target."""
        if self.phase != "aim":
            return "ignored"
        self.ammo -= 1
        if self.bonus:                                   # the relax-granted try failed too
            if self.level == 0 and EATEN_AT_START:
                self.phase = "eaten"
                self.health = 0
                return "eaten"
            if self.level > 0:
                self.level -= 1                          # the row rotates left: replay the previous level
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

    def relax(self) -> str:
        """LEFT: a relaxed breath earns one bonus try."""
        if self.phase != "relax":
            return "ignored"
        self.phase = "aim"
        self.ammo = 1
        self.bonus = True
        self.time_left = self.attempt_seconds
        return "bonus"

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
            "tier": self.tier,
            "score": self.score,
            "hits": self.hits,
            "kills": self.kills,
            "best": self.best,
            "won": self.phase == "won",
            "seconds": int(self.elapsed),
            "steps_back": self.steps_back,
        }
