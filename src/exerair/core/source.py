import asyncio
from typing import Protocol


class DeviceLink(Protocol):
    """What the UI needs from the core device. BLE/ESP-NOW code will implement this."""

    name: str
    connected: bool

    async def connect(self) -> bool: ...

    async def disconnect(self) -> None: ...


class MockDeviceLink:
    """Demo stand-in: connects after a delay, fails on every `fail_every`-th attempt."""

    name = "ExerAir Core (demo)"

    def __init__(self, delay: float = 2.5, fail_every: int = 4):
        self.delay = delay
        self.fail_every = fail_every
        self.attempts = 0
        self.connected = False

    async def connect(self) -> bool:
        self.attempts += 1
        await asyncio.sleep(self.delay)
        ok = self.fail_every == 0 or self.attempts % self.fail_every != 0
        self.connected = ok
        return ok

    async def disconnect(self) -> None:
        self.connected = False
