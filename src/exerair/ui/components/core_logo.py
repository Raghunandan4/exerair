import flet as ft


def core_logo(size: float = 100) -> ft.Control:
    """Stylized ExerAir core: end caps, body, front window with screws and pins.
    Drawn on a 120 x 84 grid and scaled to `size` wide. Update the design here."""
    s = size / 120

    def u(x):
        return x * s

    def box(x, y, w, h, color=None, radius=0, border=None, gradient=None, content=None):
        return ft.Container(
            left=u(x),
            top=u(y),
            width=u(w),
            height=u(h),
            bgcolor=color,
            border_radius=ft.BorderRadius.all(u(radius)),
            border=border,
            gradient=gradient,
            content=content,
        )

    top_face = ft.LinearGradient(
        begin=ft.Alignment.TOP_LEFT,
        end=ft.Alignment.BOTTOM_RIGHT,
        colors=["#A5A5BD", "#7B7B97"],
    )
    parts = [
        box(0, 20, 28, 46, "#17171C", 13),                 # left cap
        box(92, 20, 28, 46, "#17171C", 13),                # right cap
        box(106, 37, 9, 9, "#3A3A44", 5),                  # right port opening
        box(18, 22, 84, 58, "#2B2B33", 8),                 # front face
        box(18, 6, 84, 30, None, 9, gradient=top_face),    # top face
        box(34, 44, 52, 26, "#1D1D24", 7, border=ft.Border.all(max(1.5, u(3)), "#FFFFFF")),
        box(39, 53, 8, 8, "#FFFFFF", 4),                   # left screw
        box(73, 53, 8, 8, "#FFFFFF", 4),                   # right screw
    ]
    for x in (50, 56, 64, 70):                              # copper pins
        parts.append(box(x, 49, 3, 15, "#C8693B", 1))
    return ft.Stack(parts, width=u(120), height=u(84))
