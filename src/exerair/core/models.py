from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    email: str
    name: str
    role: str       # "patient" | "moderator"
    age_band: str   # "child" | "adult" | "senior"
