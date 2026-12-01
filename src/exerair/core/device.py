"""The Connect screen's view of the core: the DeviceLink shape from core/source.py, backed by the real link.

    EXERAIR_SOURCE=mock   (default) the old demo link, nothing else changes
    EXERAIR_SOURCE=sim    the simulated core (core/simulator.py), full protocol, no hardware
    EXERAIR_SOURCE=ble    the real ExerAir-Core over Bluetooth (needs `pip install bleak`)
"""
import os

from exerair.core.link import CoreError, CoreLink
from exerair.core.source import MockDeviceLink


class CoreDeviceLink:
    """Same surface as MockDeviceLink (name, connected, connect, disconnect) plus `.core` for the game."""

    def __init__(self, core: CoreLink, name: str):
        self.core = core
        self.name = name
        self.last_error = ""

    @property
    def connected(self) -> bool:
        return self.core.connected

    @property
    def warning(self) -> str:
        st = self.core.status
        if self.core.connected and st is not None and not st.sensor_ok:
            return "Core connected, but its pressure sensor is not responding."
        return ""

    async def connect(self) -> bool:
        if self.core.connected:
            return True
        self.last_error = ""
        try:
            await self.core.connect()
            return True
        except ImportError:
            self.last_error = "Bluetooth support is not installed (pip install bleak)."
        except CoreError as ex:
            self.last_error = str(ex)
        except Exception as ex:                      # Bluetooth off, permission denied, adapter busy...
            self.last_error = f"{type(ex).__name__}: {ex}"
        try:
            await self.core.disconnect()
        except Exception:
            pass
        return False

    async def disconnect(self) -> None:
        try:
            if self.core.connected:
                await self.core.stop()               # valves open before we let go
        except Exception:
            pass
        await self.core.disconnect()


def make_link():
    mode = os.environ.get("EXERAIR_SOURCE", "mock").strip().lower()
    if mode == "ble":
        return CoreDeviceLink(CoreLink(), "ExerAir Core")
    if mode == "sim":
        from exerair.core.simulator import SimTransport

        return CoreDeviceLink(CoreLink(SimTransport(auto_user=True)), "ExerAir Core (simulated)")
    return MockDeviceLink()
