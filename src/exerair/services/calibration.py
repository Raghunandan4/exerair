from exerair.core.storage import db, init_db


def save_calibration(user_id: int, mode: str, max_cmh2o: float, start_target: float) -> int:
    """Stores a measured maximum (strongest breath the core saw) and returns the row id."""
    init_db()
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO calibrations (user_id, mode, max_cmh2o, start_target) VALUES (?, ?, ?, ?)",
            (user_id, mode, float(max_cmh2o), float(start_target)),
        )
        return cur.lastrowid


def latest_calibration(user_id: int, mode: str):
    init_db()
    with db() as conn:
        r = conn.execute(
            "SELECT max_cmh2o, start_target, created_at FROM calibrations "
            "WHERE user_id = ? AND mode = ? ORDER BY id DESC LIMIT 1",
            (user_id, mode),
        ).fetchone()
    return None if r is None else {"value": r["max_cmh2o"], "at": r["created_at"], "source": "calibration"}


def latest_game_best(user_id: int, mode: str):
    init_db()
    with db() as conn:
        r = conn.execute(
            "SELECT best_cmh2o, played_at FROM game_scores "
            "WHERE user_id = ? AND mode = ? AND best_cmh2o > 0 ORDER BY id DESC LIMIT 1",
            (user_id, mode),
        ).fetchone()
    return None if r is None else {"value": r["best_cmh2o"], "at": r["played_at"], "source": "game"}


def previous_max(user_id: int, mode: str):
    """The newest known maximum: the last calibration or the best target hit in the last game.
    Returns {"value": cmH2O, "at": "YYYY-MM-DD HH:MM:SS", "source": "calibration"|"game"} or None."""
    found = [x for x in (latest_calibration(user_id, mode), latest_game_best(user_id, mode)) if x]
    return max(found, key=lambda x: x["at"]) if found else None
