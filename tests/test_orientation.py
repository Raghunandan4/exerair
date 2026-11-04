import asyncio
import types

import flet as ft

from exerair.ui import orientation


class FakePage:
    def __init__(self, result=None, fail=False):
        self.calls, self.tasks = [], []
        self._result, self._fail = result, fail
        self.window = types.SimpleNamespace(width=0, height=0)

    def set_allowed_device_orientations(self, orientations):
        if self._fail:
            raise RuntimeError("desktop")
        self.calls.append(orientations)
        return self._result

    def run_task(self, fn):
        self.tasks.append(fn)

    def update(self):
        pass


def test_landscape_then_portrait_resizes_window_to_iphone():
    page = FakePage()
    orientation.enter_landscape(page)
    assert (page.window.width, page.window.height) == (852, 393)
    assert ft.DeviceOrientation.LANDSCAPE_LEFT in page.calls[0]
    orientation.exit_landscape(page)
    assert (page.window.width, page.window.height) == (393, 852)
    assert ft.DeviceOrientation.PORTRAIT_UP in page.calls[1]


def test_awaitable_result_is_scheduled():
    async def make():
        return None

    page = FakePage(result=make())
    orientation.enter_landscape(page)
    assert len(page.tasks) == 1
    asyncio.run(page.tasks[0]())


def test_desktop_failure_is_swallowed():
    page = FakePage(fail=True)
    orientation.enter_landscape(page)
    assert page.window.width == 852


def test_awaitable_failure_is_swallowed():
    """On desktop Flet raises 'only supported on mobile platforms' inside the task."""

    async def boom():
        raise RuntimeError("only supported on mobile platforms")

    page = FakePage(result=boom())
    orientation.enter_landscape(page)
    asyncio.run(page.tasks[0]())  # must not raise
