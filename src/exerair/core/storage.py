import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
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
        conn.execute(SCHEMA)
