from dataclasses import dataclass

from exerair.core.models import User


@dataclass
class AppState:
    user: User | None = None
    link: object | None = None      # DeviceLink, created when first needed
    theme_mode: str = "system"      # "system" | "light" | "dark"
