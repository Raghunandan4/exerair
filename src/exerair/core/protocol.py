"""Text protocol of the ExerAir core firmware (v0.1), spoken over the Nordic UART service.

Everything here is plain Python: no Bluetooth, no UI. The firmware sends newline-terminated lines in chunks
of 20 bytes, so a line can arrive in pieces. Pressure is in cmH2O: exhale is positive, inhale is negative.
"""
from dataclasses import dataclass, field

DEVICE_NAME = "ExerAir-Core"
NUS_SERVICE = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"
NUS_RX = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"      # app -> core (write)
NUS_TX = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"      # core -> app (notify)

TARGETS = (5, 15, 35, 55, 75, 90, 120, 150, 175, 190)   # cmH2O levels the valves can be set to
CAL_ATTEMPTS = 3
DIRECTIONS = ("E", "I", "B")                           # E = exhale (MEP), I = inhale (MIP), B = both


def nearest_target(value: float) -> int:
    """The valve level the core would pick for a wanted pressure (it always snaps to its own table)."""
    return min(TARGETS, key=lambda t: abs(t - value))


# ---------------------------------------------------------------- messages from the core
@dataclass(frozen=True)
class Pressure:
    value: float


@dataclass(frozen=True)
class Ready:
    version: str


@dataclass(frozen=True)
class Status:
    mode: str                 # IDLE | CAL | TRAIN
    direction: str            # E | I | B | -
    target_e: float
    target_i: float
    battery_v: float
    sensor_ok: bool


@dataclass(frozen=True)
class Tare:
    offset: float


@dataclass(frozen=True)
class Error:
    code: str
    detail: str = ""


@dataclass(frozen=True)
class Idle:
    reason: str


@dataclass(frozen=True)
class Live:
    on: bool


@dataclass(frozen=True)
class TrainStarted:
    direction: str


@dataclass(frozen=True)
class Target:
    direction: str
    target: float
    angle: int


@dataclass(frozen=True)
class Breath:
    direction: str
    peak: float
    target: float
    hit: bool


@dataclass(frozen=True)
class CalTest:
    direction: str
    target: float


@dataclass(frozen=True)
class CalPass:
    direction: str
    target: float
    peak: float


@dataclass(frozen=True)
class CalMiss:
    direction: str
    target: float
    peak: float
    tries: int
    max_tries: int


@dataclass(frozen=True)
class CalResult:
    direction: str
    start_target: float       # first target the user could NOT reach (or the top one if all were reached)
    max_peak: float           # strongest breath seen while testing this direction


@dataclass(frozen=True)
class CalDone:
    start_targets: dict = field(default_factory=dict)   # {"E": 35.0, "I": 55.0}


@dataclass(frozen=True)
class CalTimeout:
    pass


@dataclass(frozen=True)
class Button:
    """A D-pad key on the core (firmware 0.2+): BTN,UP,1 = pressed, BTN,UP,0 = released."""
    name: str                 # UP | DOWN | LEFT | RIGHT
    pressed: bool


BUTTON_NAMES = ("UP", "DOWN", "LEFT", "RIGHT")


@dataclass(frozen=True)
class Buttons:
    """Reply to BTNS: which D-pad keys are held right now, e.g. BTNS,1000 -> {"UP": True, "DOWN": False, ...}."""
    held: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Unknown:
    raw: str


def parse_line(line: str):
    """One line from the core -> a message object (or None for an empty line). Never raises."""
    line = line.strip()
    if not line:
        return None
    p = line.split(",")
    k = p[0]
    try:
        if k == "P":
            return Pressure(float(p[1]))
        if k == "READY":
            return Ready(p[1])
        if k == "ST":
            return Status(p[1], p[2], float(p[3][1:]), float(p[4][1:]), float(p[5].rstrip("V")), p[6] == "SENS_OK")
        if k == "TARE":
            return Tare(float(p[1]))
        if k == "ERR":
            return Error(p[1], ",".join(p[2:]))
        if k == "IDLE":
            return Idle(p[1] if len(p) > 1 else "")
        if k == "LIVE":
            return Live(p[1] == "ON")
        if k == "TRAIN":
            return TrainStarted(p[1])
        if k == "TGT":
            return Target(p[1], float(p[2]), int(p[3]))
        if k == "BTN":
            return Button(p[1], p[2] == "1")
        if k == "BTNS":
            bits = p[1]
            if len(bits) != len(BUTTON_NAMES) or set(bits) - {"0", "1"}:
                return Unknown(line)
            return Buttons({n: b == "1" for n, b in zip(BUTTON_NAMES, bits)})
        if k == "BR":
            return Breath(p[1], float(p[2]), float(p[3]), p[4] == "HIT")
        if k == "CAL":
            if p[1] == "DONE":
                return CalDone({tok[0]: float(tok[1:]) for tok in p[2:] if tok})
            if p[1] == "TIMEOUT":
                return CalTimeout()
            d, what = p[1], p[2]
            if what == "TEST":
                return CalTest(d, float(p[3]))
            if what == "PASS":
                return CalPass(d, float(p[3]), float(p[4]))
            if what == "MISS":
                tries, mx = p[5].split("/")
                return CalMiss(d, float(p[3]), float(p[4]), int(tries), int(mx))
            if what == "RESULT":
                return CalResult(d, float(p[3]), float(p[5]))
    except (IndexError, ValueError):
        pass
    return Unknown(line)


class LineBuffer:
    """Puts the 20-byte pieces back together and hands out whole lines."""

    def __init__(self):
        self._buf = ""

    def feed(self, data: bytes) -> list:
        self._buf += data.decode("utf-8", errors="replace")
        *lines, self._buf = self._buf.split("\n")
        return [x.strip("\r") for x in lines if x.strip()]


# ---------------------------------------------------------------- commands to the core
def command(name: str, *args) -> bytes:
    """command("SET", "E", 35) -> b"SET,E,35\n". Keep every command under 20 bytes (the core reads one write at a time)."""
    out = ",".join([name, *[str(a) for a in args]]) + "\n"
    data = out.encode()
    if len(data) > 20:
        raise ValueError(f"command too long for one BLE write: {out!r}")
    return data
