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

SESSIONS_V3 = """
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('mip', 'mep')),
    reps INTEGER NOT NULL CHECK (reps >= 0),
    peak_cmh2o REAL NOT NULL DEFAULT 0,
    seconds INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

SESSIONS_IDX_V3 = "CREATE INDEX IF NOT EXISTS idx_sessions_user_day ON sessions (user_id, day)"

TROPHIES_V3 = """
CREATE TABLE IF NOT EXISTS user_trophies (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    trophy_key TEXT NOT NULL,
    unlocked_on TEXT NOT NULL,
    PRIMARY KEY (user_id, trophy_key)
)
"""

CONSULT_V5 = """
CREATE TABLE IF NOT EXISTS consult_shares (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    contact_id TEXT NOT NULL,
    method TEXT NOT NULL CHECK (method IN ('chat', 'voice', 'video')),
    topics TEXT NOT NULL DEFAULT '',
    scopes TEXT NOT NULL DEFAULT '',
    range_key TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    revoked_at TEXT
)
"""

CONSULT_IDX_V5 = "CREATE INDEX IF NOT EXISTS idx_shares_user ON consult_shares (user_id, revoked_at)"

GAME_V6 = """
CREATE TABLE IF NOT EXISTS game_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mode TEXT NOT NULL CHECK (mode IN ('mip', 'mep')),
    tier TEXT NOT NULL,
    score INTEGER NOT NULL,
    hits INTEGER NOT NULL,
    kills INTEGER NOT NULL,
    best_cmh2o REAL NOT NULL DEFAULT 0,
    won INTEGER NOT NULL DEFAULT 0,
    seconds INTEGER NOT NULL DEFAULT 0,
    played_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

GAME_IDX_V6 = "CREATE INDEX IF NOT EXISTS idx_game_scores_user ON game_scores (user_id, mode, tier, score)"

CLINIC_V7 = """
CREATE TABLE IF NOT EXISTS clinicians (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    clinic_name TEXT NOT NULL
)
"""
CLINIC_REQ_V7 = """
CREATE TABLE IF NOT EXISTS clinic_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinician_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    patient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scope TEXT NOT NULL CHECK (scope IN ('live', 'weekly', 'monthly', 'yearly', 'all')),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'denied', 'revoked')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at TEXT
)
"""
CLINIC_REQ_IDX_V7 = "CREATE INDEX IF NOT EXISTS idx_clinic_requests ON clinic_requests (patient_id, status, clinician_id)"
CLINIC_LOG_V7 = """
CREATE TABLE IF NOT EXISTS clinic_access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clinician_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    patient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    what TEXT NOT NULL,
    at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
LIVE_STATE_V7 = """
CREATE TABLE IF NOT EXISTS live_state (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    updated REAL NOT NULL,
    payload TEXT NOT NULL
)
"""
LIVE_EVENTS_V7 = """
CREATE TABLE IF NOT EXISTS live_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ts REAL NOT NULL,
    text TEXT NOT NULL
)
"""
LIVE_EVENTS_IDX_V7 = "CREATE INDEX IF NOT EXISTS idx_live_events_user ON live_events (user_id, id)"

CALIBRATION_V8 = """
CREATE TABLE IF NOT EXISTS calibrations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    mode TEXT NOT NULL CHECK (mode IN ('mip', 'mep')),
    max_cmh2o REAL NOT NULL,
    start_target REAL NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
CALIBRATION_IDX_V8 = "CREATE INDEX IF NOT EXISTS idx_calibrations_user ON calibrations (user_id, mode, id)"

# version -> statements. Never edit an old entry; add a new version instead.
MIGRATIONS = {
    1: [USERS_V1],
    2: ["ALTER TABLE users ADD COLUMN updated_at TEXT", PROFILES_V2],
    3: [SESSIONS_V3, SESSIONS_IDX_V3, TROPHIES_V3],
    4: ["ALTER TABLE user_profiles ADD COLUMN theme_mode TEXT NOT NULL DEFAULT 'system'"],
    5: [CONSULT_V5, CONSULT_IDX_V5],
    6: [GAME_V6, GAME_IDX_V6],
    7: [CLINIC_V7, CLINIC_REQ_V7, CLINIC_REQ_IDX_V7, CLINIC_LOG_V7, LIVE_STATE_V7, LIVE_EVENTS_V7, LIVE_EVENTS_IDX_V7],
    8: [CALIBRATION_V8, CALIBRATION_IDX_V8],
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
