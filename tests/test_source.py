import asyncio

from exerair.core.source import MockDeviceLink


def test_mock_link_fails_every_nth_attempt():
    link = MockDeviceLink(delay=0, fail_every=3)
    results = [asyncio.run(link.connect()) for _ in range(3)]
    assert results == [True, True, False]
    assert link.connected is False


def test_disconnect():
    link = MockDeviceLink(delay=0, fail_every=0)
    assert asyncio.run(link.connect()) is True
    asyncio.run(link.disconnect())
    assert link.connected is False
