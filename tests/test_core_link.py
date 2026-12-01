import asyncio

from exerair.core import protocol as P
from exerair.core.link import CoreError, CoreLink
from exerair.core.simulator import SimTransport


def test_parse_every_line_the_firmware_can_send():
    assert P.parse_line("P,-12.3") == P.Pressure(-12.3)
    assert P.parse_line("READY,0.1") == P.Ready("0.1")
    assert P.parse_line("ST,TRAIN,E,E35,I55,3.91V,SENS_OK") == P.Status("TRAIN", "E", 35, 55, 3.91, True)
    assert P.parse_line("ST,IDLE,-,E5,I5,3.70V,SENS_ERR").sensor_ok is False
    assert P.parse_line("TARE,0.12") == P.Tare(0.12)
    assert P.parse_line("ERR,UNKNOWN,FOO") == P.Error("UNKNOWN", "FOO")
    assert P.parse_line("IDLE,DISCONNECTED") == P.Idle("DISCONNECTED")
    assert P.parse_line("LIVE,ON") == P.Live(True)
    assert P.parse_line("TRAIN,B") == P.TrainStarted("B")
    assert P.parse_line("TGT,E,35,54") == P.Target("E", 35, 54)
    assert P.parse_line("BR,I,60.5,55,HIT") == P.Breath("I", 60.5, 55, True)
    assert P.parse_line("BR,E,20.0,35,MISS").hit is False
    assert P.parse_line("CAL,E,TEST,5") == P.CalTest("E", 5)
    assert P.parse_line("CAL,E,PASS,5,12.3") == P.CalPass("E", 5, 12.3)
    assert P.parse_line("CAL,I,MISS,35,20.1,2/3") == P.CalMiss("I", 35, 20.1, 2, 3)
    assert P.parse_line("CAL,E,RESULT,35,MAX,41.2") == P.CalResult("E", 35, 41.2)
    assert P.parse_line("CAL,DONE,E35,I55") == P.CalDone({"E": 35, "I": 55})
    assert P.parse_line("CAL,TIMEOUT") == P.CalTimeout()
    assert isinstance(P.parse_line("garbage,1,2"), P.Unknown)
    assert isinstance(P.parse_line("P,not-a-number"), P.Unknown)
    assert P.parse_line("   ") is None


def test_lines_survive_20_byte_chunks():
    buf = P.LineBuffer()
    text = b"ST,TRAIN,E,E35,I55,3.91V,SENS_OK\nP,1.5\n"
    out = []
    for i in range(0, len(text), 20):
        out += buf.feed(text[i:i + 20])
    assert out == ["ST,TRAIN,E,E35,I55,3.91V,SENS_OK", "P,1.5"]


def test_commands_fit_one_write_and_snap_targets():
    assert P.command("SET", "E", 35) == b"SET,E,35\n"
    assert P.nearest_target(60) == 55 and P.nearest_target(1) == 5 and P.nearest_target(500) == 190


def test_connect_turns_live_on_and_reports_pressure():
    async def run():
        sim = SimTransport(sample_dt=0.01)
        link = CoreLink(sim)
        await link.connect()
        assert link.version == "0.1" and sim.live is True      # connect() already switched LIVE on
        await sim.blow("E", 20, 0.3)
        assert link.connected
        await link.disconnect()
    asyncio.run(run())


def test_calibration_climbs_until_the_user_stops_reaching_targets():
    async def run():
        sim = SimTransport(sample_dt=0.01)
        link = CoreLink(sim)
        await link.connect()
        task = asyncio.create_task(link.calibrate("E", timeout=20))
        await asyncio.sleep(0.05)
        for peak in (8, 20, 40):                     # passes 5, 15, 35
            await sim.blow("E", peak, 0.3)
        for _ in range(3):                           # misses 55 three times
            await sim.blow("E", 45, 0.3)
        result = await task
        assert result.start_targets == {"E": 55}
        assert result.max_peaks["E"] == 45
        assert sim.mode == "IDLE"
        await link.disconnect()
    asyncio.run(run())


def test_training_reports_hits_and_misses():
    async def run():
        sim = SimTransport(sample_dt=0.01)
        link = CoreLink(sim)
        await link.connect()
        seen = []
        link.subscribe(lambda m: seen.append(m) if isinstance(m, P.Breath) else None)
        assert await link.set_target("E", 60) == 55
        await link.train("E")
        await sim.blow("E", 70, 0.3)
        await sim.blow("E", 30, 0.3)
        await sim.blow("I", 70, 0.3)                 # not the trained direction: ignored
        assert [b.hit for b in seen] == [True, False]
        await link.disconnect()
    asyncio.run(run())


def test_tare_only_while_idle_and_errors_are_raised():
    async def run():
        sim = SimTransport(sample_dt=0.01)
        link = CoreLink(sim)
        await link.connect()
        assert await link.tare() == 0.12
        await link.train("B")
        try:
            await link.tare()
            raise AssertionError("tare should have failed")
        except CoreError:
            pass
        await link.stop()
        assert sim.mode == "IDLE"
        await link.disconnect()
    asyncio.run(run())


def test_lost_link_is_reported():
    async def run():
        sim = SimTransport(sample_dt=0.01)
        link = CoreLink(sim)
        await link.connect()
        got = []
        link.subscribe(got.append)
        sim.drop_link()
        assert link.connected is False
        assert any(isinstance(m, P.Idle) and m.reason == "DISCONNECTED" for m in got)
    asyncio.run(run())
