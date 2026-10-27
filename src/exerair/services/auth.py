import hashlib
import hmac
import os
import re
import sqlite3

from exerair.core.models import User
from exerair.core.storage import db, init_db

ITERATIONS = 600_000
ROLES = ("patient", "moderator")
AGE_BANDS = ("child", "adult", "senior")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(Exception):
    pass


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2${ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt_hex), int(iters)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, bytes.fromhex(digest_hex))


def create_user(email, name, password, role="patient", age_band="adult") -> User:
    init_db()
    email = email.strip().lower()
    name = name.strip()
    if not name:
        raise AuthError("Please enter your name.")
    if not EMAIL_RE.match(email):
        raise AuthError("Please enter a valid email address.")
    if len(password) < 8:
        raise AuthError("Password must be at least 8 characters.")
    if role not in ROLES or age_band not in AGE_BANDS:
        raise AuthError("Invalid role or age group.")
    try:
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO users (email, name, role, age_band, password_hash) "
                "VALUES (?, ?, ?, ?, ?)",
                (email, name, role, age_band, hash_password(password)),
            )
            user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        raise AuthError("An account with this email already exists.")
    return User(user_id, email, name, role, age_band)


def authenticate(email: str, password: str) -> User:
    init_db()
    with db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    if row is None or not verify_password(password, row["password_hash"]):
        raise AuthError("Incorrect email or password.")
    return User(row["id"], row["email"], row["name"], row["role"], row["age_band"])
