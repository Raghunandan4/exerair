"""Talk to the ExerAir core from the terminal.

    python scripts/core_probe.py            # the real core over Bluetooth
    python scripts/core_probe.py --sim      # a pretend core (no hardware)

Type a command and press Enter:  STATUS  TARE  LIVE,ON  CAL,E  CAL,B  TRAIN,E  SET,E,35  UP,E  DOWN,I  STOP
Every line the core sends is printed. Type  quit  to leave.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from exerair.core import protocol as P
from exerair.core.link import CoreError, CoreLink
from exerair.core.simulator import SimTransport


async def main(use_sim: bool) -> None:
    link = CoreLink(SimTransport(auto_user=True) if use_sim else None, auto_live=False)
    last_p = [0.0]

    def show(msg):
        if isinstance(msg, P.Pressure):
            if abs(msg.value - last_p[0]) >= 1.0:          # keep the screen readable: only print real changes
                print(f"  P {msg.value:+6.1f} cmH2O")
                last_p[0] = msg.value
        else:
            print(f"< {msg}")

    link.subscribe(show)
    print("Connecting..." + (" (simulated core)" if use_sim else ""))
    try:
        await link.connect()
    except CoreError as ex:
        print(ex)
        return
    print(f"Connected. Firmware {link.version}. Type commands (quit to leave).")
    while True:
        raw = await asyncio.to_thread(sys.stdin.readline)
        if raw == "":                                   # end of input
            break
        line = raw.strip()
        if line.lower() in ("quit", "exit"):
            break
        if not line:
            continue
        name, *args = line.split(",")
        try:
            await link.send(name.upper(), *args)
        except (CoreError, ValueError) as ex:
            print(ex)
    await link.disconnect()


asyncio.run(main("--sim" in sys.argv))
