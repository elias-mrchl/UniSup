"""Student university wishlist persistence and retrieval."""

import sqlite3
from typing import Any, Mapping

from . import university_service
from .i18n import msg

MAX_MERGE_IDS = 100


def _parse_uni_id(raw: Any) -> int:
    if isinstance(raw, bool):
        return 0
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return 0
    return val if val > 0 else 0


def list_wishlist_ids(conn: sqlite3.Connection, user_id: int) -> list[int]:
    """Return saved university IDs for a user, newest first."""
    rows = conn.execute(
        "SELECT university_id FROM wishlists WHERE user_id = ? ORDER BY created_at DESC, university_id ASC",
        (user_id,),
    ).fetchall()
    return [int(r["university_id"]) for r in rows]


def list_wishlist(conn: sqlite3.Connection, user_id: int, lang: str) -> list[dict[str, Any]]:
    """Return full localized university summaries in the user's wishlist."""
    rows = conn.execute(
        """
        SELECT u.*, c.code AS category_code, c.name_en AS cat_en, c.name_fr AS cat_fr,
               w.created_at AS saved_at
        FROM wishlists w
        JOIN universities u ON u.id = w.university_id
        JOIN university_categories c ON c.id = u.category_id
        WHERE w.user_id = ?
        ORDER BY w.created_at DESC, u.id ASC
        """,
        (user_id,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        item = university_service._university_summary(r, lang)
        item["saved_at"] = r["saved_at"]
        out.append(item)
    return out


def add_to_wishlist(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Add a university to the user's wishlist if it exists."""
    uni_id = _parse_uni_id(payload.get("university_id"))
    if not uni_id:
        return 400, {"error": msg("bad_request", lang)}
    exists = conn.execute("SELECT id FROM universities WHERE id = ?", (uni_id,)).fetchone()
    if not exists:
        return 404, {"error": msg("not_found", lang)}
    conn.execute(
        "INSERT OR IGNORE INTO wishlists (user_id, university_id) VALUES (?, ?)",
        (user_id, uni_id),
    )
    conn.commit()
    return 200, {"saved": True, "university_id": uni_id, "ids": list_wishlist_ids(conn, user_id)}


def remove_from_wishlist(
    conn: sqlite3.Connection,
    user_id: int,
    uni_id: int,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Remove a university from the user's wishlist."""
    if uni_id <= 0:
        return 400, {"error": msg("bad_request", lang)}
    conn.execute(
        "DELETE FROM wishlists WHERE user_id = ? AND university_id = ?",
        (user_id, uni_id),
    )
    conn.commit()
    return 200, {"saved": False, "university_id": uni_id, "ids": list_wishlist_ids(conn, user_id)}


def merge_wishlist(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Merge guest-saved university IDs into the signed-in user's wishlist."""
    raw_ids = payload.get("university_ids")
    if not isinstance(raw_ids, list):
        return 400, {"error": msg("bad_request", lang)}
    clean_ids: list[int] = []
    seen: set[int] = set()
    for raw in raw_ids[:MAX_MERGE_IDS]:
        uid = _parse_uni_id(raw)
        if uid and uid not in seen:
            seen.add(uid)
            clean_ids.append(uid)
    if clean_ids:
        placeholders = ", ".join("?" for _ in clean_ids)
        valid_rows = conn.execute(
            f"SELECT id FROM universities WHERE id IN ({placeholders})",
            clean_ids,
        ).fetchall()
        valid_ids = {int(r["id"]) for r in valid_rows}
        for uid in clean_ids:
            if uid in valid_ids:
                conn.execute(
                    "INSERT OR IGNORE INTO wishlists (user_id, university_id) VALUES (?, ?)",
                    (user_id, uid),
                )
        conn.commit()
    return 200, {
        "wishlist": list_wishlist(conn, user_id, lang),
        "ids": list_wishlist_ids(conn, user_id),
    }

