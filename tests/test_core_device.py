import asyncio

from exerair.core.device import CoreDeviceLink, make_link
from exerair.core.link import CoreLink, CoreNotFound
from exerair.core.simulator import SimTransport
from exerair.core.source import MockDeviceLink


class NoCore:
    on_data = on_disconnect = None

    async def open(self, timeout=10.0):
        raise CoreNotFound("No ExerAir-Core found.")

    async def write(self, data): ...

    async def close(self): ...


def test_sim_link_connects_and_disconnects_like_the_mock():
    async def run():
        link = CoreDeviceLink(CoreLink(SimTransport(sample_dt=0.01)), "ExerAir Core (simulated)")
        assert link.connected is False
        assert await link.connect() is True and link.connected is True
        assert await link.connect() is True            # already connected: still fine
        await link.disconnect()
        assert link.connected is False
    asyncio.run(run())


def test_failure_returns_false_and_keeps_the_reason():
    async def run():
        link = CoreDeviceLink(CoreLink(NoCore()), "ExerAir Core")
        assert await link.connect() is False
        assert "No ExerAir-Core" in link.last_error and link.connected is False
    asyncio.run(run())


def test_make_link_picks_by_environment(monkeypatch):
    monkeypatch.delenv("EXERAIR_SOURCE", raising=False)
    assert isinstance(make_link(), MockDeviceLink)
    monkeypatch.setenv("EXERAIR_SOURCE", "sim")
    assert isinstance(make_link(), CoreDeviceLink)
    monkeypatch.setenv("EXERAIR_SOURCE", "ble")
    assert isinstance(make_link(), CoreDeviceLink)
