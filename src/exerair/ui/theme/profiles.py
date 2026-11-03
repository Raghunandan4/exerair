from dataclasses import dataclass


@dataclass(frozen=True)
class Profile:
    key: str
    text_scale: float
    tile_height: int
    button_height: int
    radius: int
    ring_size: int
    ring_stroke: int
    bg: str
    card_bg: str
    text: str
    grid: bool          # True: 2x2 tiles, False: full-width rows
    greeting: str
    subtitle: str
    mip_label: str
    mep_label: str


PROFILES = {
    "child": Profile(
        "child", 1.1, 120, 64, 28, 170, 18, "#FFF3D6", "#FFFFFF", "#2B1B17", True,
        "Hey {name}!", "Ready to power up your lungs?",
        "Breathe in", "Breathe out",
    ),
    "adult": Profile(
        "adult", 1.0, 112, 54, 20, 170, 16, "#FAF7F5", "#FFFFFF", "#1E1E1E", True,
        "Hi, {name}", "Here is your progress today.",
        "Inhale (MIP)", "Exhale (MEP)",
    ),
    "senior": Profile(
        "senior", 1.3, 92, 68, 16, 190, 22, "#FFFFFF", "#F4F1EE", "#000000", False,
        "Good day, {name}", "Today's breathing goals.",
        "Breathe in (MIP)", "Breathe out (MEP)",
    ),
}


def profile_for(age_band: str) -> Profile:
    return PROFILES.get(age_band, PROFILES["adult"])
