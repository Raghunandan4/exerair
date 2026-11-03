import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

USERS_V1 = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('patient', 'moderator')),
    age_band TEXT NOT NULL CHECK (age_band IN ('child', 'adult', 'senior')),
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

PROFILES_V2 = """
CREATE TABLE IF NOT EXISTS user_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    phone TEXT,
    avatar_color TEXT NOT NULL DEFAULT '#8C1D40',
    height_cm INTEGER,
    weight_kg REAL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

# version -> statements. Never edit an old entry; add a new version instead.
MIGRATIONS = {
    1: [USERS_V1],
    2: ["ALTER TABLE users ADD COLUMN updated_at TEXT", PROFILES_V2],
}


def db_path() -> Path:
    base = (
        os.getenv("EXERAIR_DB_DIR")
        or os.getenv("FLET_APP_STORAGE_DATA")
        or str(Path.cwd() / "data")
    )
    folder = Path(base)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "exerair.db"


@contextmanager
def db():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db() -> None:
    with db() as conn:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for version in sorted(MIGRATIONS):
            if version > current:
                for stmt in MIGRATIONS[version]:
                    conn.execute(stmt)
                conn.execute(f"PRAGMA user_version = {version}")
