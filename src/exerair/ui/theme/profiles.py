from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Profile:
    key: str
    text_scale: float
    tile_height: int
    button_height: int
    radius: int
    progress: str                 # "rings" | "bars"
    ring_size: int
    ring_stroke: int
    bg_colors: tuple              # 1 color = solid, 2 = vertical gradient
    card_bg: str
    card_border: str | None
    text: str
    muted: str
    header_text: str
    mip_color: str
    mep_color: str
    tile_colors: tuple | None     # filled colored tiles (child) or None
    tile_accents: tuple           # icon colors when tiles are not filled
    grid: bool
    streak_style: str             # "stars" | "fire" | "text"
    mascot: bool
    greeting: str
    subtitle: str
    mip_label: str
    mep_label: str


# Structure + LIGHT palette
_BASE = {
    "child": Profile(
        key="child", text_scale=1.1, tile_height=130, button_height=64, radius=32,
        progress="rings", ring_size=180, ring_stroke=20,
        bg_colors=("#7C4DFF", "#1C6FE0"),
        card_bg="#FFFFFF", card_border=None,
        text="#2B1B4D", muted="#6B5B8C", header_text="#FFFFFF",
        mip_color="#E8317F", mep_color="#00998F",
        tile_colors=("#FF8A00", "#00B3A6", "#2DB84D", "#FF4FA3"),
        tile_accents=(), grid=True, streak_style="stars", mascot=True,
        greeting="Hey {name}!", subtitle="Blow, breathe, win stars!",
        mip_label="Breathe in", mep_label="Breathe out",
    ),
    "adult": Profile(
        key="adult", text_scale=1.0, tile_height=112, button_height=54, radius=22,
        progress="rings", ring_size=180, ring_stroke=16,
        bg_colors=("#EEF3FF", "#DCE6FF"),
        card_bg="#FFFFFF", card_border="#D3DDF5",
        text="#0B1020", muted="#4A5878", header_text="#0B1020",
        mip_color="#E8431A", mep_color="#0077B6",
        tile_colors=None,
        tile_accents=("#E8431A", "#0077B6", "#B7791F", "#6D4AFF"),
        grid=True, streak_style="fire", mascot=False,
        greeting="Hi, {name}", subtitle="Your session at a glance.",
        mip_label="Inhale \u00b7 MIP", mep_label="Exhale \u00b7 MEP",
    ),
    "senior": Profile(
        key="senior", text_scale=1.3, tile_height=92, button_height=68, radius=16,
        progress="bars", ring_size=190, ring_stroke=22,
        bg_colors=("#FFFFFF",),
        card_bg="#F4F1EE", card_border=None,
        text="#000000", muted="#333333", header_text="#8C1D40",
        mip_color="#B3412A", mep_color="#1F6F8B",
        tile_colors=None,
        tile_accents=("#B3412A", "#1F6F8B", "#8C1D40", "#8C1D40"),
        grid=False, streak_style="text", mascot=False,
        greeting="Good day, {name}", subtitle="Today's breathing goals.",
        mip_label="Breathe in (MIP)", mep_label="Breathe out (MEP)",
    ),
}

# DARK palette overrides
_DARK = {
    "child": dict(
        bg_colors=("#1B1145", "#0B3A5B"), card_bg="#2A1F63", card_border=None,
        text="#FFFFFF", muted="#C6BDF2", header_text="#FFFFFF",
        mip_color="#FF6FB5", mep_color="#2DE0D2",
        tile_colors=("#E67300", "#008F86", "#23963D", "#D63384"),
    ),
    "adult": dict(
        bg_colors=("#0B0D14", "#1A1F3A"), card_bg="#1B2033", card_border="#2A3050",
        text="#FFFFFF", muted="#9AA3C0", header_text="#FFFFFF",
        mip_color="#FF5E3A", mep_color="#27E0FF",
        tile_accents=("#FF5E3A", "#27E0FF", "#FFC627", "#B388FF"),
    ),
    "senior": dict(
        bg_colors=("#101114",), card_bg="#1E2024", card_border=None,
        text="#FFFFFF", muted="#D0D3D9", header_text="#FFD479",
        mip_color="#FF8A65", mep_color="#4FC3F7",
        tile_accents=("#FF8A65", "#4FC3F7", "#FFD479", "#FFD479"),
    ),
}


def profile_for(age_band: str, dark: bool = False) -> Profile:
    key = age_band if age_band in _BASE else "adult"
    base = _BASE[key]
    return replace(base, **_DARK[key]) if dark else base
