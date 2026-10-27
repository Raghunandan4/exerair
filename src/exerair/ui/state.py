from dataclasses import dataclass

from exerair.core.models import User


@dataclass
class AppState:
    user: User | None = None
