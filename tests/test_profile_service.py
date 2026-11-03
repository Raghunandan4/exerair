import sqlite3

import pytest

from exerair.core.storage import MIGRATIONS, db_path, init_db
from exerair.services import auth, profile


@pytest.fixture(autouse=True)
def tmp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("EXERAIR_DB_DIR", str(tmp_path))


def _user():
    return auth.create_user("p@x.com", "Pat Lee", "password123", "patient", "adult")


def test_update_profile_roundtrip():
    u = _user()
    updated = profile.update_profile(
        u.id, name="Patricia Lee", age_band="senior", phone="480-555-0100",
        height_cm="165", weight_kg="60.5", avatar_color=profile.AVATAR_COLORS[2],
    )
    assert updated.name == "Patricia Lee" and updated.age_band == "senior"
    data = profile.get_profile(u.id)
    assert data.height_cm == 165 and data.weight_kg == 60.5
    assert data.avatar_color == profile.AVATAR_COLORS[2]


def test_validation_errors():
    u = _user()
    with pytest.raises(auth.AuthError):
        profile.update_profile(u.id, name="", age_band="adult")
    with pytest.raises(auth.AuthError):
        profile.update_profile(u.id, name="A", age_band="adult", height_cm="999")
    with pytest.raises(auth.AuthError):
        profile.update_profile(u.id, name="A", age_band="adult", phone="abc")


def test_change_password_requires_current():
    u = _user()
    with pytest.raises(auth.AuthError):
        profile.change_password(u.id, "wrong-pass", "newpassword1")
    profile.change_password(u.id, "password123", "newpassword1")
    assert auth.authenticate("p@x.com", "newpassword1").id == u.id
    with pytest.raises(auth.AuthError):
        auth.authenticate("p@x.com", "password123")


def test_change_email_unique_and_password_checked():
    u = _user()
    auth.create_user("taken@x.com", "Other", "password123")
    with pytest.raises(auth.AuthError):
        profile.change_email(u.id, "password123", "taken@x.com")
    with pytest.raises(auth.AuthError):
        profile.change_email(u.id, "bad-password", "new@x.com")
    assert profile.change_email(u.id, "password123", "New@x.com").email == "new@x.com"


def test_migrates_old_database():
    path = db_path()
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE,"
        " name TEXT NOT NULL, role TEXT NOT NULL, age_band TEXT NOT NULL,"
        " password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    conn.commit()
    conn.close()
    init_db()
    conn = sqlite3.connect(path)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    conn.close()
    assert "user_profiles" in tables
    assert version == max(MIGRATIONS)
