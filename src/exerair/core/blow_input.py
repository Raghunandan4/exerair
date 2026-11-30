"""Turns the core's live pressure and breath reports into the game's inputs. No UI, no Bluetooth.

The game keeps working through press("up" | "right" | "left"); this class decides when each one happens:

  aim phase    pressure reaches the target while blowing           -> "up"    (reached it, instantly)
               a breath ends below the target                      -> "right" (could not reach)
  relax phase  one slow, gentle breath held for RELAX_SECONDS      -> "left"  (relaxed breath done)
  gauge        follows the live pressure
  target       the core is told whenever the game moves to a new target
"""

RELAX_SECONDS = 2.0        # how long the gentle breath must last
RELAX_MAX_FRAC = 0.4       # ... and stay at or below this share of the current target
RELAX_MAX_FLOOR = 8.0      # ... but never demand less than this, so low targets still have a usable window
RELAX_MIN_CMH2O = 2.0      # ... and above this (it has to be a real breath)
REARM_BELOW = 2.0          # after a hit, pressure must drop below this before the next hit can count
GAUGE_STEP = 1.0           # redraw the gauge only when the pressure moved this much


class BlowInput:
    def __init__(self, direction, game, press, draw, is_busy, set_target, show_prompt_buttons):
        self.direction = direction          # "I" = inhale (MIP), "E" = exhale (MEP)
        self.game = game
        self.press = press
        self.draw = draw
        self.is_busy = is_busy
        self.set_target = set_target
        self.show_prompt_buttons = show_prompt_buttons
        self.armed = True
        self.breath_scored = False          # the breath in progress already scored a live hit
        self.drawn = 0.0
        self.buttons_visible = False
        self.core_target = game.target
        self.relax_for = 0.0
        self.last_t = None

    def pressure(self, signed_value: float, now: float) -> None:
        """One live sample (cmH2O, exhale +, inhale -). `now` is a clock in seconds."""
        v = max(signed_value if self.direction == "E" else -signed_value, 0.0)
        dt = 0.0 if self.last_t is None else min(now - self.last_t, 0.5)
        self.last_t = now
        busy = self.is_busy()
        phase = self.game.phase

        if not busy and (abs(v - self.drawn) >= GAUGE_STEP or (v == 0.0 and self.drawn != 0.0)):
            self.drawn = v
            self.draw(v)
        if v < REARM_BELOW:
            self.armed = True

        want = phase == "prompt" and not busy
        if want != self.buttons_visible:
            self.buttons_visible = want
            self.show_prompt_buttons(want)

        if self.game.target != self.core_target:
            self.core_target = self.game.target
            self.set_target(self.core_target)

        if busy:
            self.relax_for = 0.0
            return
        if phase == "aim":
            self.relax_for = 0.0
            if self.armed and v >= self.game.target:
                self.armed = False
                self.breath_scored = True
                self.press("up")
        elif phase == "relax":
            if RELAX_MIN_CMH2O <= v <= max(RELAX_MAX_FRAC * self.game.target, RELAX_MAX_FLOOR):
                self.relax_for += dt
                if self.relax_for >= RELAX_SECONDS:
                    self.relax_for = 0.0
                    self.press("left")
            else:
                self.relax_for = 0.0
        else:
            self.relax_for = 0.0

    def breath(self, direction: str, peak: float) -> None:
        """The core reports a finished breath (peak in cmH2O)."""
        if direction != self.direction:
            return
        if self.breath_scored:              # this breath already counted as a hit while it was happening
            self.breath_scored = False
            return
        if self.is_busy() or self.game.phase != "aim":
            return
        # the live stream samples at 10 Hz and can step over a short peak; the core's own peak is exact
        self.press("up" if peak >= self.game.target else "right")
