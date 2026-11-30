"""Talks to the ExerAir core: connect, send commands, receive typed messages.

    link = CoreLink()                      # real core over Bluetooth (needs `pip install bleak`)
    link = CoreLink(SimTransport())        # simulated core, no hardware (core/simulator.py)
    await link.connect()
    link.subscribe(lambda msg: ...)        # every message from the core, in order
    link.pressure                          # latest live pressure (cmH2O, exhale +, inhale -)

Pure asyncio. It never touches the UI, so Flet screens can run it with page.run_task(...).
"""
import asyncio
from dataclasses import dataclass, field

from exerair.core import protocol as P


class CoreError(Exception):
    pass


class CoreNotFound(CoreError):
    pass


# ---------------------------------------------------------------- real Bluetooth
class BleakTransport:
    """Nordic UART over BLE with Bleak. Finds the core by its service UUID or by its name."""

    def __init__(self, name: str = P.DEVICE_NAME):
        self.name = name
        self.on_data = lambda data: None
        self.on_disconnect = lambda: None
        self._client = None

    async def open(self, timeout: float = 10.0) -> None:
        from bleak import BleakClient, BleakScanner      # imported here so tests and the simulator need no Bluetooth

        def match(device, adv):
            uuids = [u.lower() for u in (adv.service_uuids or [])]
            return P.NUS_SERVICE in uuids or (device.name or adv.local_name or "") == self.name

        device = await BleakScanner.find_device_by_filter(match, timeout=timeout)
        if device is None:
            raise CoreNotFound(f"No {self.name} found. Is it powered on and not connected to another phone?")
        self._client = BleakClient(device, disconnected_callback=lambda _c: self.on_disconnect())
        await self._client.connect()
        await self._client.start_notify(P.NUS_TX, lambda _h, data: self.on_data(bytes(data)))

    async def write(self, data: bytes) -> None:
        size = max(20, (getattr(self._client, "mtu_size", 23) or 23) - 3)
        for i in range(0, len(data), size):
            await self._client.write_gatt_char(P.NUS_RX, data[i:i + size], response=True)

    async def close(self) -> None:
        if self._client is not None:
            try:
                await self._client.disconnect()
            except Exception:
                pass


# ---------------------------------------------------------------- the link
@dataclass
class Calibration:
    start_targets: dict = field(default_factory=dict)   # {"E": 35.0, "I": 55.0}  first level not reached
    max_peaks: dict = field(default_factory=dict)       # {"E": 41.2, "I": 63.0}  strongest breath per direction


class CoreLink:
    def __init__(self, transport=None, auto_live: bool = True):
        self.transport = transport or BleakTransport()
        self.auto_live = auto_live
        self.connected = False
        self.version = None
        self.status = None
        self.pressure = 0.0
        self._buf = P.LineBuffer()
        self._listeners = []
        self._waiters = []
        self._loop = None
        self.transport.on_data = self._on_bytes
        self.transport.on_disconnect = self._on_lost

    # ---- connection
    async def connect(self, timeout: float = 10.0) -> None:
        self._loop = asyncio.get_running_loop()
        await self.transport.open(timeout)
        self.connected = True
        try:
            await self.wait_for(P.Ready, timeout=1.5)        # the core says READY right after connecting,
        except asyncio.TimeoutError:                          # but that can land before notifications are on
            pass
        if self.status is None:                               # so ask once; this also proves the link works
            try:
                await self._ask("STATUS", (), P.Status, timeout=3.0)
            except asyncio.TimeoutError:
                await self.disconnect()
                raise CoreError("Connected, but the core is not answering. Power-cycle it and try again.")
        if self.auto_live:
            await self._ask("LIVE", ("ON",), P.Live)          # the core forgets LIVE every time the link drops

    async def disconnect(self) -> None:
        self.connected = False
        await self.transport.close()

    def _on_lost(self) -> None:
        self.connected = False
        self.pressure = 0.0
        self._dispatch(P.Idle("DISCONNECTED"))

    # ---- listening
    def subscribe(self, fn):
        self._listeners.append(fn)
        return lambda: self._listeners.remove(fn) if fn in self._listeners else None

    def _on_bytes(self, data: bytes) -> None:
        for line in self._buf.feed(data):
            msg = P.parse_line(line)
            if msg is not None:
                self._dispatch(msg)

    def _dispatch(self, msg) -> None:
        if isinstance(msg, P.Pressure):
            self.pressure = msg.value
        elif isinstance(msg, P.Status):
            self.status = msg
        elif isinstance(msg, P.Ready):
            self.version = msg.version
        for fn in list(self._listeners):
            try:
                fn(msg)
            except Exception:
                pass
        for waiter in list(self._waiters):
            types, predicate, fut = waiter
            if isinstance(msg, types) and (predicate is None or predicate(msg)) and not fut.done():
                fut.set_result(msg)
                self._waiters.remove(waiter)

    def _expect(self, types, predicate=None):
        fut = asyncio.get_running_loop().create_future()
        entry = (types, predicate, fut)
        self._waiters.append(entry)
        return entry

    async def _await(self, entry, timeout: float):
        try:
            return await asyncio.wait_for(entry[2], timeout)
        finally:
            if entry in self._waiters:
                self._waiters.remove(entry)

    async def wait_for(self, types, timeout: float = 5.0, predicate=None):
        return await self._await(self._expect(types, predicate), timeout)

    async def _ask(self, name: str, args, types, timeout: float = 5.0):
        """Send a command and wait for its answer. The waiter is set up first, so a fast reply is never missed."""
        entry = self._expect(types)
        try:
            await self.send(name, *args)
        except Exception:
            self._waiters.remove(entry)
            raise
        return await self._await(entry, timeout)

    # ---- commands
    async def send(self, name: str, *args) -> None:
        if not self.connected:
            raise CoreError("Not connected to the core")
        await self.transport.write(P.command(name, *args))

    async def ask_status(self) -> P.Status:
        return await self._ask("STATUS", (), P.Status)

    async def tare(self) -> float:
        """Zero the sensor. Only works while idle, with the mouthpiece open to air."""
        msg = await self._ask("TARE", (), (P.Tare, P.Error))
        if isinstance(msg, P.Error):
            raise CoreError(f"Tare failed: {msg.code}")
        return msg.offset

    async def live(self, on: bool = True) -> None:
        await self.send("LIVE", "ON" if on else "OFF")

    async def stop(self) -> None:
        """Valves open, back to idle. Returns when the core confirms."""
        await self._ask("STOP", (), P.Idle)

    async def train(self, direction: str) -> None:
        msg = await self._ask("TRAIN", (direction,), (P.TrainStarted, P.Error))
        if isinstance(msg, P.Error):
            raise CoreError(f"Could not start training: {msg.code}")

    async def set_target(self, direction: str, value: float) -> float:
        """Ask for a pressure. The core snaps to its nearest level and tells us which one it chose."""
        msg = await self._ask("SET", (direction, int(round(value))), (P.Target, P.Error))
        if isinstance(msg, P.Error):
            raise CoreError(f"Could not set target: {msg.code}")
        return msg.target

    async def calibrate(self, direction: str, timeout: float = 180.0) -> Calibration:
        """Runs the core's own calibration (it asks the user for rising pressures) and returns when it is done.
        Subscribe to CalTest / CalPass / CalMiss to show progress while this runs."""
        result = Calibration()
        unsubscribe = self.subscribe(
            lambda m: result.max_peaks.__setitem__(m.direction, m.max_peak) if isinstance(m, P.CalResult) else None
        )
        try:
            done = await self._ask("CAL", (direction,), (P.CalDone, P.CalTimeout, P.Error), timeout=timeout)
        finally:
            unsubscribe()
        if isinstance(done, P.CalTimeout):
            raise CoreError("Calibration timed out: no breath for 60 seconds")
        if isinstance(done, P.Error):
            raise CoreError(f"Calibration failed: {done.code}")
        result.start_targets = dict(done.start_targets)
        return result
