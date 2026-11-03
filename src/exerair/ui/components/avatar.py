import flet as ft


def initials(name: str) -> str:
    parts = name.split()
    if not parts:
        return "?"
    last = parts[-1][0] if len(parts) > 1 else ""
    return (parts[0][0] + last).upper()


def avatar(name: str, color: str, size: int = 48, on_click=None) -> ft.Container:
    return ft.Container(
        width=size,
        height=size,
        bgcolor=color,
        border_radius=ft.BorderRadius.all(size / 2),
        border=ft.Border.all(2, ft.Colors.with_opacity(0.7, "#FFFFFF")),
        alignment=ft.Alignment.CENTER,
        on_click=on_click,
        content=ft.Text(
            initials(name), size=size * 0.38, weight=ft.FontWeight.BOLD, color="#FFFFFF"
        ),
    )
