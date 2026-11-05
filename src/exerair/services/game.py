from exerair.core.storage import db, init_db
from exerair.services.history import add_session


def save_run(user_id: int, mode: str, summary: dict) -> dict:
    """Stores a finished run and returns {"id": row id, "rank": 1-based rank in mode + tier}.

    A run with at least one hit is also logged as a normal training session, so it counts
    toward History, the daily rings and trophies.
    """
    init_db()
    tier, score = summary["tier"], int(summary["score"])
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO game_scores (user_id, mode, tier, score, hits, kills, best_cmh2o, won, seconds) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                user_id, mode, tier, score, int(summary["hits"]), int(summary["kills"]),
                float(summary["best"]), 1 if summary["won"] else 0, int(summary["seconds"]),
            ),
        )
        run_id = cur.lastrowid
        # earlier runs with an equal or higher score rank ahead of this one
        ahead = conn.execute(
            "SELECT COUNT(*) FROM game_scores "
            "WHERE user_id = ? AND mode = ? AND tier = ? AND id != ? AND score >= ?",
            (user_id, mode, tier, run_id, score),
        ).fetchone()[0]
    if int(summary["hits"]) > 0:
        add_session(user_id, mode, int(summary["hits"]), float(summary["best"]), max(1, int(summary["seconds"])))
    return {"id": run_id, "rank": ahead + 1}


def top_scores(user_id: int, mode: str, tier: str, limit: int = 3) -> list:
    init_db()
    with db() as conn:
        rows = conn.execute(
            "SELECT id, score, tier, hits, kills, best_cmh2o, won, seconds, played_at FROM game_scores "
            "WHERE user_id = ? AND mode = ? AND tier = ? ORDER BY score DESC, id ASC LIMIT ?",
            (user_id, mode, tier, limit),
        ).fetchall()
    return [
        {
            "id": r["id"], "score": r["score"], "tier": r["tier"], "hits": r["hits"], "kills": r["kills"],
            "best": r["best_cmh2o"], "won": bool(r["won"]), "seconds": r["seconds"], "played_at": r["played_at"],
        }
        for r in rows
    ]


def best_score(user_id: int, mode: str, tier: str):
    top = top_scores(user_id, mode, tier, 1)
    return top[0]["score"] if top else None
