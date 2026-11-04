import re
import sqlite3
from dataclasses import dataclass

from exerair.core.models import User
from exerair.core.storage import db, init_db
from exerair.services.auth import (
    AGE_BANDS,
    EMAIL_RE,
    AuthError,
    hash_password,
    verify_password,
)

AVATAR_COLORS = (
    "#8C1D40", "#E4572E", "#2E86AB", "#2DB84D",
    "#7C4DFF", "#FF4FA3", "#D97706", "#0F766E",
)
DEFAULT_AVATAR = AVATAR_COLORS[0]
PHONE_RE = re.compile(r"^[0-9+()\-\s]{7,20}$")


@dataclass(frozen=True)
class ProfileData:
    phone: str | None
    avatar_color: str
    height_cm: int | None
    weight_kg: float | None
    theme_mode: str = "system"


def _opt_number(text, lo, hi, label, cast):
    text = str(text if text is not None else "").strip()
    if not text:
        return None
    try:
        value = cast(text)
    except ValueError:
        raise AuthError(f"{label} must be a number.")
    if not lo <= value <= hi:
        raise AuthError(f"{label} must be between {lo} and {hi}.")
    return value


def get_user(user_id: int) -> User:
    init_db()
    with db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise AuthError("Account not found.")
    return User(row["id"], row["email"], row["name"], row["role"], row["age_band"])


def get_profile(user_id: int) -> ProfileData:
    init_db()
    with db() as conn:
        row = conn.execute(
            "SELECT phone, avatar_color, height_cm, weight_kg, theme_mode "
            "FROM user_profiles WHERE user_id = ?",
            (user_id,),
        ).fetchone()
    if row is None:
        return ProfileData(None, DEFAULT_AVATAR, None, None)
    return ProfileData(
        row["phone"], row["avatar_color"], row["height_cm"], row["weight_kg"], row["theme_mode"]
    )


def update_profile(
    user_id: int,
    *,
    name: str,
    age_band: str,
    phone: str = "",
    height_cm: str = "",
    weight_kg: str = "",
    avatar_color: str = DEFAULT_AVATAR,
) -> User:
    init_db()
    name = str(name or "").strip()
    if not name or len(name) > 60:
        raise AuthError("Name must be 1 to 60 characters.")
    if age_band not in AGE_BANDS:
        raise AuthError("Invalid age group.")
    phone = str(phone or "").strip() or None
    if phone and not PHONE_RE.match(phone):
        raise AuthError("Phone number looks invalid.")
    height = _opt_number(height_cm, 50, 250, "Height", int)
    weight = _opt_number(weight_kg, 10, 400, "Weight", float)
    if avatar_color not in AVATAR_COLORS:
        avatar_color = DEFAULT_AVATAR

    with db() as conn:
        conn.execute(
            "UPDATE users SET name = ?, age_band = ?, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = ?",
            (name, age_band, user_id),
        )
        conn.execute(
            "INSERT INTO user_profiles (user_id, phone, avatar_color, height_cm, weight_kg) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET "
            "phone = excluded.phone, avatar_color = excluded.avatar_color, "
            "height_cm = excluded.height_cm, weight_kg = excluded.weight_kg, "
            "updated_at = CURRENT_TIMESTAMP",
            (user_id, phone, avatar_color, height, weight),
        )
    return get_user(user_id)


def _check_password(user_id: int, password: str) -> None:
    with db() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    if row is None or not verify_password(password or "", row["password_hash"]):
        raise AuthError("Current password is incorrect.")


def change_password(user_id: int, current: str, new: str) -> None:
    init_db()
    _check_password(user_id, current)
    if len(new or "") < 8:
        raise AuthError("New password must be at least 8 characters.")
    if new == current:
        raise AuthError("New password must be different from the current one.")
    with db() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (hash_password(new), user_id),
        )


def change_email(user_id: int, current_password: str, new_email: str) -> User:
    init_db()
    _check_password(user_id, current_password)
    new_email = (new_email or "").strip().lower()
    if not EMAIL_RE.match(new_email):
        raise AuthError("Please enter a valid email address.")
    try:
        with db() as conn:
            conn.execute(
                "UPDATE users SET email = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_email, user_id),
            )
    except sqlite3.IntegrityError:
        raise AuthError("An account with this email already exists.")
    return get_user(user_id)


THEME_MODES = ("system", "light", "dark")


def set_theme_mode(user_id: int, mode: str) -> None:
    init_db()
    if mode not in THEME_MODES:
        raise AuthError("Invalid theme.")
    with db() as conn:
        conn.execute(
            "INSERT INTO user_profiles (user_id, theme_mode) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET theme_mode = excluded.theme_mode, "
            "updated_at = CURRENT_TIMESTAMP",
            (user_id, mode),
        )


def member_since(user_id: int) -> str | None:
    init_db()
    with db() as conn:
        row = conn.execute("SELECT created_at FROM users WHERE id = ?", (user_id,)).fetchone()
    return row["created_at"][:10] if row else None
