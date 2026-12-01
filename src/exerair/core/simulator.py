"""A pretend ExerAir core that speaks the real protocol, for building and testing without the hardware.

    sim = SimTransport()                       # you drive it:  await sim.blow("E", 40)
    sim = SimTransport(auto_user=True)         # a virtual person breathes in and out by itself

It follows the firmware's rules: 10 Hz pressure while LIVE is on, 20-byte pieces, calibration that climbs the target
table, breath reports in TRAIN mode, and valves-open on STOP.
"""
import asyncio
import math
import random

from exerair.core import protocol as P

ANGLES = (18, 36, 54, 72, 90, 108, 126, 144, 162, 180)


class SimTransport:
    def __init__(self, sample_dt: float = 0.1, auto_user: bool = False, seed: int = 1, user_pause: float = 1.5):
        self.on_data = lambda data: None
        self.on_disconnect = lambda: None
        self.sample_dt = sample_dt
        self.auto_user = auto_user
        self.user_pause = user_pause
        self.rng = random.Random(seed)
        self.is_open = False
        self.pressure = 0.0
        self.live = False
        self.mode = "IDLE"
        self.dir_e = self.dir_i = False
        self.level_e = self.level_i = 0
        self.battery = 3.91
        self.sensor_ok = True
        self._tasks = []
        self._cal_dirs = []
        self._cal_idx = self._cal_level = self._cal_tries = 0
        self._cal_max = 0.0
        self._cal_result = {}

    # ---- transport API
    async def open(self, timeout: float = 10.0) -> None:
        self.is_open = True
        self._tasks.append(asyncio.create_task(self._stream()))
        if self.auto_user:
            self._tasks.append(asyncio.create_task(self._virtual_user()))
        asyncio.get_running_loop().call_soon(self._hello)

    async def write(self, data: bytes) -> None:
        for line in data.decode().split("\n"):
            if line.strip():
                self._run(line.strip().upper())

    async def close(self) -> None:
        self.is_open = False
        for t in self._tasks:
            t.cancel()
        self._tasks.clear()

    def drop_link(self) -> None:
        """Pretend the phone walked away: the firmware opens the valves and forgets LIVE."""
        self.live = False
        self.mode = "IDLE"
        self.dir_e = self.dir_i = False
        self.is_open = False
        self.on_disconnect()

    # ---- output
    def _emit(self, text: str) -> None:
        raw = text.encode()
        for i in range(0, len(raw), 20):
            self.on_data(raw[i:i + 20])

    def _hello(self) -> None:
        self._emit("READY,0.1\n")
        self._status()

    def _dir_name(self) -> str:
        return "B" if self.dir_e and self.dir_i else "E" if self.dir_e else "I" if self.dir_i else "-"

    def _status(self) -> None:
        self._emit(f"ST,{self.mode},{self._dir_name()},E{P.TARGETS[self.level_e]},I{P.TARGETS[self.level_i]},"
                   f"{self.battery:.2f}V,{'SENS_OK' if self.sensor_ok else 'SENS_ERR'}\n")

    async def _stream(self) -> None:
        while self.is_open:
            await asyncio.sleep(self.sample_dt)
            if self.live:
                self._emit(f"P,{self.pressure:.1f}\n")

    # ---- commands (same behaviour as the firmware)
    def _run(self, c: str) -> None:
        parts = c.split(",")
        cmd, a1, a2 = parts[0], parts[1] if len(parts) > 1 else "", parts[2] if len(parts) > 2 else ""
        e, i = a1 in ("E", "B"), a1 in ("I", "B")
        if cmd in ("?", "STATUS"):
            return self._status()
        if cmd in ("STOP", "IDLE"):
            return self._open_all("STOP")
        if cmd == "TARE":
            if self.mode != "IDLE":
                return self._emit("ERR,TARE_ONLY_IN_IDLE\n")
            return self._emit("TARE,0.12\n")
        if cmd == "LIVE":
            self.live = a1 in ("ON", "1")
            return self._emit(f"LIVE,{'ON' if self.live else 'OFF'}\n")
        if cmd in ("CAL", "TRAIN") and not self.sensor_ok:
            return self._emit("ERR,SENSOR\n")
        if cmd in ("CAL", "TRAIN", "SET", "UP", "DOWN") and not (e or i):
            return self._emit("ERR,DIR\n")
        if cmd == "CAL":
            self._cal_dirs = [d for d, on in (("E", e), ("I", i)) if on]
            self._cal_idx, self._cal_result = 0, {}
            self.mode, self.dir_e, self.dir_i = "CAL", e, i
            return self._cal_start()
        if cmd == "TRAIN":
            self.mode, self.dir_e, self.dir_i = "TRAIN", e, i
            self._emit(f"TRAIN,{self._dir_name()}\n")
            return self._send_targets(e, i)
        if cmd in ("SET", "UP", "DOWN"):
            delta = 1 if cmd == "UP" else -1 if cmd == "DOWN" else 0
            if cmd == "SET" and not a2:
                return self._emit("ERR,VALUE\n")
            if self.mode == "CAL":
                return self._emit("ERR,BUSY_CAL\n")
            level = lambda cur: max(0, min(9, cur + delta if delta else P.TARGETS.index(P.nearest_target(float(a2)))))
            if e:
                self.level_e = level(self.level_e)
            if i:
                self.level_i = level(self.level_i)
            return self._send_targets(e, i)
        self._emit(f"ERR,UNKNOWN,{cmd}\n")

    def _send_targets(self, e: bool, i: bool) -> None:
        if e:
            self._emit(f"TGT,E,{P.TARGETS[self.level_e]},{ANGLES[self.level_e]}\n")
        if i:
            self._emit(f"TGT,I,{P.TARGETS[self.level_i]},{ANGLES[self.level_i]}\n")

    def _open_all(self, why: str) -> None:
        self.mode, self.dir_e, self.dir_i = "IDLE", False, False
        self._emit(f"IDLE,{why}\n")

    # ---- calibration (mirrors calStartDir / calOnBreath / calFinishDir)
    def _cal_start(self) -> None:
        self._cal_level = self._cal_tries = 0
        self._cal_max = 0.0
        self._emit(f"CAL,{self._cal_dirs[self._cal_idx]},TEST,{P.TARGETS[0]}\n")

    def _cal_finish(self, start_level: int) -> None:
        d = self._cal_dirs[self._cal_idx]
        self._cal_result[d] = start_level
        if d == "E":
            self.level_e = start_level
        else:
            self.level_i = start_level
        self._emit(f"CAL,{d},RESULT,{P.TARGETS[start_level]},MAX,{self._cal_max:.1f}\n")
        self._cal_idx += 1
        if self._cal_idx < len(self._cal_dirs):
            return self._cal_start()
        done = "".join(f",{k}{P.TARGETS[v]}" for k, v in self._cal_result.items())
        self._emit(f"CAL,DONE{done}\n")
        self.mode, self.dir_e, self.dir_i = "IDLE", False, False

    def _cal_breath(self, sign: int, peak: float) -> None:
        d = self._cal_dirs[self._cal_idx]
        if (d == "E") != (sign > 0):
            return
        self._cal_max = max(self._cal_max, peak)
        t = P.TARGETS[self._cal_level]
        if peak >= t:
            self._emit(f"CAL,{d},PASS,{t},{peak:.1f}\n")
            if self._cal_level == len(P.TARGETS) - 1:
                return self._cal_finish(self._cal_level)
            self._cal_level += 1
            self._cal_tries = 0
            self._emit(f"CAL,{d},TEST,{P.TARGETS[self._cal_level]}\n")
        else:
            self._cal_tries += 1
            self._emit(f"CAL,{d},MISS,{t},{peak:.1f},{self._cal_tries}/{P.CAL_ATTEMPTS}\n")
            if self._cal_tries >= P.CAL_ATTEMPTS:
                self._cal_finish(self._cal_level)

    # ---- a person blowing
    async def blow(self, direction: str, peak: float, seconds: float = 0.4) -> None:
        """One breath: pressure rises to `peak` and falls back. direction 'E' = exhale (+), 'I' = inhale (-)."""
        sign = 1 if direction == "E" else -1
        steps = max(2, int(seconds / self.sample_dt))
        for k in range(1, steps + 1):
            self.pressure = sign * peak * math.sin(math.pi * k / (steps + 1))
            await asyncio.sleep(self.sample_dt)
        self.pressure = 0.0
        if peak < 3.0 or seconds < 0.25:          # the firmware ignores tiny or very short blips
            return
        if self.mode == "CAL":
            self._cal_breath(sign, peak)
        elif self.mode == "TRAIN" and ((direction == "E" and self.dir_e) or (direction == "I" and self.dir_i)):
            t = P.TARGETS[self.level_e if direction == "E" else self.level_i]
            self._emit(f"BR,{direction},{peak:.1f},{t},{'HIT' if peak >= t else 'MISS'}\n")

    async def _virtual_user(self) -> None:
        while self.is_open:
            await asyncio.sleep(self.user_pause)
            if self.mode == "TRAIN":
                d = "E" if self.dir_e and (not self.dir_i or self.rng.random() < 0.5) else "I"
                t = P.TARGETS[self.level_e if d == "E" else self.level_i]
                await self.blow(d, t * self.rng.uniform(0.7, 1.3), 1.0)
            elif self.mode == "CAL":
                d = self._cal_dirs[self._cal_idx]
                t = P.TARGETS[self._cal_level]
                await self.blow(d, t * self.rng.uniform(0.85, 1.25), 1.0)
