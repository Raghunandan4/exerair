import inspect

import flet as ft


def _apply(page, orientations) -> None:
    """Lock device orientation on mobile. Safe to call anywhere; ignored on desktop."""
    try:
        result = page.set_allowed_device_orientations(orientations)
        if inspect.isawaitable(result):
            async def _wait():
                try:
                    await result
                except Exception:
                    pass

            page.run_task(_wait)
    except Exception:
        pass


def _resize(page, width: int, height: int) -> None:
    """Desktop preview: reshape the window. Ignored on phones."""
    try:
        page.window.width = width
        page.window.height = height
        page.update()
    except Exception:
        pass


def enter_landscape(page) -> None:
    _apply(page, [ft.DeviceOrientation.LANDSCAPE_LEFT, ft.DeviceOrientation.LANDSCAPE_RIGHT])
    _resize(page, 852, 393)


def exit_landscape(page) -> None:
    _apply(page, [ft.DeviceOrientation.PORTRAIT_UP, ft.DeviceOrientation.PORTRAIT_DOWN])
    _resize(page, 393, 852)
