"""Breath Blaster rules (no UI, no Flet). Same logic can run on the phone and on the ESP32-S3.

Manual level tiers (cmH2O targets, one per rep):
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
REPS_PER_MONSTER = 5
MONSTERS_PER_RUN = 3
KILL_BONUS = 50
MISS_DAMAGE = 20
HIT_HEAL = 10
AMMO_SLOTS = TRIES + 1     # two normal tries plus one relax bonus


class Game:
    def __init__(self, tier: str = "T1", monsters: int = MONSTERS_PER_RUN, attempt_seconds: float = ATTEMPT_SECONDS):
        if tier not in TIERS:
            raise ValueError(f"unknown tier {tier!r}")
        self.tier = tier
        self.targets = TIERS[tier]
        self.monsters = monsters
        self.attempt_seconds = attempt_seconds
        self.rep = 0               # reps completed on the current monster
        self.ammo = TRIES          # tries left for the current target
        self.bonus = False         # True while playing the relax-granted final try
        self.phase = "aim"         # "aim" | "relax" | "eaten" | "won"
        self.time_left = attempt_seconds
        self.score = 0
        self.hits = 0
        self.kills = 0
        self.best = 0
        self.health = 100
        self.elapsed = 0.0

    # ---- read-only helpers ----
    @property
    def over(self) -> bool:
        return self.phase in ("eaten", "won")

    @property
    def target(self) -> int:
        return self.targets[min(self.rep, len(self.targets) - 1)]

    @property
    def monster_number(self) -> int:
        """1-based number of the monster you are fighting."""
        return min(self.kills + 1, self.monsters)

    # ---- inputs: each returns an event name ----
    def fire(self) -> str:
        """UP: the user reached the target."""
        if self.phase != "aim":
            return "ignored"
        self.hits += 1
        self.best = max(self.best, self.target)
        self.score += self.target + int(self.time_left)
        self.health = min(100, self.health + HIT_HEAL)
        self.rep += 1
        self.ammo, self.bonus = TRIES, False
        self.time_left = self.attempt_seconds
        if self.rep >= REPS_PER_MONSTER:
            self.kills += 1
            self.score += KILL_BONUS
            self.rep = 0
            if self.kills >= self.monsters:
                self.phase = "won"
                return "win"
            return "kill"
        return "hit"

    def miss(self) -> str:
        """RIGHT (or the timer running out): the user could not reach the target."""
        if self.phase != "aim":
            return "ignored"
        self.ammo -= 1
        if self.bonus:
            self.phase = "eaten"
            self.health = 0
            return "eaten"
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
        }
