"""Messages between a student and a university's school accounts.

One thread per (student, university). Every school account of a university shares that
university's inbox. A thread is only reachable by its student and by the school accounts of its
university; anything else answers 404 so thread ids cannot be probed.
"""

import sqlite3
from typing import Any, Mapping, Optional

from .i18n import msg, pick_localized
from .school_service import as_int, school_university_id

MAX_BODY_LEN = 2000
RATE_LIMIT_PER_MINUTE = 20
HISTORY_PAGE = 100
SNIPPET_LEN = 120


def _inbox_owner(user: Mapping[str, Any]) -> Optional[str]:
    if user.get("role") == "student":
        return "student"
    if school_university_id(user) is not None:
        return "school"
    return None


def _incoming(owner: str) -> str:
    """SQL test for a message addressed to this side (the school's colleagues share one inbox)."""
    return "m.sender_id != t.student_id" if owner == "student" else "m.sender_id = t.student_id"


def _from_my_side(owner: str, sender_id: int, student_id: int) -> bool:
    return sender_id == student_id if owner == "student" else sender_id != student_id


def _application_status(conn: sqlite3.Connection, student_id: int, university_id: int) -> Optional[str]:
    row = conn.execute(
        "SELECT status FROM applications WHERE student_id = ? AND university_id = ?", (student_id, university_id)
    ).fetchone()
    return row["status"] if row else None


def _school_can_write(conn: sqlite3.Connection, student_id: int, university_id: int, thread_id: Optional[int]) -> bool:
    """A school may write to students who applied (and still share their profile) or wrote first."""
    status = _application_status(conn, student_id, university_id)
    if status == "withdrawn":
        return False
    if status is not None:
        return True
    if thread_id is None:
        return False
    wrote = conn.execute(
        "SELECT 1 FROM messages WHERE thread_id = ? AND sender_id = ? LIMIT 1", (thread_id, student_id)
    ).fetchone()
    return wrote is not None


def _student_label(conn: sqlite3.Connection, row: sqlite3.Row) -> str:
    if _application_status(conn, row["student_id"], row["university_id"]) == "withdrawn":
        return "—"
    return row["student_name"] or f"#{row['student_id']}"


def _load_thread(conn: sqlite3.Connection, user: Mapping[str, Any], thread_id: int) -> Optional[sqlite3.Row]:
    row = conn.execute(
        """
        SELECT t.*, u.name_en, u.name_fr, s.full_name AS student_name
        FROM message_threads t
        JOIN universities u ON u.id = t.university_id
        JOIN users s ON s.id = t.student_id
        WHERE t.id = ?
        """,
        (thread_id,),
    ).fetchone()
    if not row:
        return None
    owner = _inbox_owner(user)
    if owner == "student" and row["student_id"] == user["id"]:
        return row
    if owner == "school" and row["university_id"] == school_university_id(user):
        return row
    return None


def _counterpart(conn: sqlite3.Connection, user: Mapping[str, Any], row: sqlite3.Row, lang: str) -> str:
    if _inbox_owner(user) == "student":
        return pick_localized(row, "name", lang)
    return _student_label(conn, row)


def list_threads(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
    owner = _inbox_owner(user)
    if owner is None:
        return 403, {"error": msg("forbidden", lang)}
    if owner == "student":
        scope, scope_id = "t.student_id = ?", user["id"]
    else:
        scope, scope_id = "t.university_id = ?", school_university_id(user)
    rows = conn.execute(
        f"""
        SELECT t.id, t.university_id, t.student_id, u.name_en, u.name_fr, s.full_name AS student_name,
            (SELECT body FROM messages WHERE thread_id = t.id ORDER BY id DESC LIMIT 1) AS last_body,
            (SELECT created_at FROM messages WHERE thread_id = t.id ORDER BY id DESC LIMIT 1) AS last_at,
            (SELECT sender_id FROM messages WHERE thread_id = t.id ORDER BY id DESC LIMIT 1) AS last_sender,
            (SELECT COUNT(*) FROM messages m
                WHERE m.thread_id = t.id AND {_incoming(owner)} AND m.read_at IS NULL) AS unread
        FROM message_threads t
        JOIN universities u ON u.id = t.university_id
        JOIN users s ON s.id = t.student_id
        WHERE {scope}
        ORDER BY (SELECT MAX(id) FROM messages WHERE thread_id = t.id) DESC
        LIMIT 200
        """,
        (scope_id,),
    ).fetchall()
    threads = [
        {
            "id": r["id"],
            "university_id": r["university_id"],
            "student_id": r["student_id"] if owner == "school" else None,
            "with": _counterpart(conn, user, r, lang),
            "last_message": (r["last_body"] or "")[:SNIPPET_LEN],
            "last_at": r["last_at"],
            "last_from_me": _from_my_side(owner, r["last_sender"], r["student_id"]),
            "unread": r["unread"],
        }
        for r in rows
    ]
    return 200, {"threads": threads}


def get_thread(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    thread_id: int,
    before_id: Optional[int],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    thread = _load_thread(conn, user, thread_id)
    if not thread:
        return 404, {"error": msg("not_found", lang)}
    owner = _inbox_owner(user)
    from_school = "sender_id != ?" if owner == "student" else "sender_id = ?"
    conn.execute(
        f"UPDATE messages SET read_at = datetime('now') WHERE thread_id = ? AND {from_school} AND read_at IS NULL",
        (thread_id, thread["student_id"]),
    )
    conn.commit()
    params: list[Any] = [thread_id]
    older = ""
    if before_id is not None:
        older = " AND id < ?"
        params.append(before_id)
    rows = conn.execute(
        f"SELECT id, sender_id, body, created_at, read_at FROM messages WHERE thread_id = ?{older} ORDER BY id DESC LIMIT ?",
        params + [HISTORY_PAGE],
    ).fetchall()
    messages = [
        {
            "id": r["id"],
            "mine": _from_my_side(owner, r["sender_id"], thread["student_id"]),
            "body": r["body"],
            "created_at": r["created_at"],
            "read": r["read_at"] is not None,
        }
        for r in reversed(rows)
    ]
    if owner == "student":
        can_write = True
    else:
        can_write = _school_can_write(conn, thread["student_id"], thread["university_id"], thread_id)
    return 200, {
        "thread": {
            "id": thread["id"],
            "with": _counterpart(conn, user, thread, lang),
            "university_id": thread["university_id"],
            "can_write": can_write,
        },
        "messages": messages,
        "has_more": len(rows) == HISTORY_PAGE,
    }


def _clean_body(payload: Mapping[str, Any], lang: str) -> tuple[Optional[str], Optional[tuple[int, dict]]]:
    body = payload.get("body")
    if not isinstance(body, str):
        return None, (400, {"error": msg("bad_request", lang)})
    body = body.replace("\r\n", "\n").replace("\x00", "").strip()
    if not body:
        return None, (400, {"error": msg("message_empty", lang)})
    if len(body) > MAX_BODY_LEN:
        return None, (400, {"error": msg("message_too_long", lang)})
    return body, None


def _rate_limited(conn: sqlite3.Connection, user_id: int) -> bool:
    sent = conn.execute(
        "SELECT COUNT(*) FROM messages WHERE sender_id = ? AND created_at >= datetime('now', '-60 seconds')",
        (user_id,),
    ).fetchone()[0]
    return sent >= RATE_LIMIT_PER_MINUTE


def _insert_message(conn: sqlite3.Connection, thread_id: int, user_id: int, body: str) -> dict[str, Any]:
    cur = conn.execute(
        "INSERT INTO messages (thread_id, sender_id, body) VALUES (?, ?, ?)", (thread_id, user_id, body)
    )
    conn.commit()
    return {"id": cur.lastrowid, "mine": True, "body": body, "read": False}


def post_message(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    thread_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    thread = _load_thread(conn, user, thread_id)
    if not thread:
        return 404, {"error": msg("not_found", lang)}
    body, invalid = _clean_body(payload, lang)
    if invalid:
        return invalid
    if _inbox_owner(user) == "school" and not _school_can_write(
        conn, thread["student_id"], thread["university_id"], thread_id
    ):
        return 403, {"error": msg("cannot_write", lang)}
    if _rate_limited(conn, user["id"]):
        return 429, {"error": msg("rate_limited", lang)}
    return 201, {"message": _insert_message(conn, thread_id, user["id"], body)}


def _resolve_thread_participants(
    conn: sqlite3.Connection,
    owner: str,
    user: Mapping[str, Any],
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[Optional[tuple[int, int]], Optional[tuple[int, dict[str, Any]]]]:
    if owner == "student":
        uni_id = as_int(payload.get("university_id"))
        if uni_id is None or not conn.execute("SELECT 1 FROM universities WHERE id = ?", (uni_id,)).fetchone():
            return None, (404, {"error": msg("not_found", lang)})
        has_school = conn.execute(
            "SELECT 1 FROM users WHERE role = 'school' AND university_id = ? LIMIT 1", (uni_id,)
        ).fetchone()
        if not has_school:
            return None, (409, {"error": msg("school_unavailable", lang)})
        return (uni_id, int(user["id"])), None
    uni_id = school_university_id(user)
    student_id = as_int(payload.get("student_id"))
    student = conn.execute("SELECT id FROM users WHERE id = ? AND role = 'student'", (student_id,)).fetchone()
    if uni_id is None or student_id is None or not student:
        return None, (404, {"error": msg("not_found", lang)})
    return (uni_id, student_id), None


def start_thread(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Student: write to a university. School: write to one of its applicants."""
    owner = _inbox_owner(user)
    if owner is None:
        return 403, {"error": msg("forbidden", lang)}
    body, invalid = _clean_body(payload, lang)
    if invalid:
        return invalid

    participants, err = _resolve_thread_participants(conn, owner, user, payload, lang)
    if err or participants is None:
        return err or (404, {"error": msg("not_found", lang)})
    uni_id, student_id = participants

    thread = conn.execute(
        "SELECT id FROM message_threads WHERE university_id = ? AND student_id = ?", (uni_id, student_id)
    ).fetchone()
    if owner == "school" and not _school_can_write(conn, student_id, uni_id, thread["id"] if thread else None):
        return 403, {"error": msg("cannot_write", lang)}
    if _rate_limited(conn, user["id"]):
        return 429, {"error": msg("rate_limited", lang)}

    if thread:
        thread_id, code = thread["id"], 200
    else:
        cur = conn.execute(
            "INSERT INTO message_threads (university_id, student_id) VALUES (?, ?)", (uni_id, student_id)
        )
        thread_id, code = cur.lastrowid, 201
    return code, {"thread_id": thread_id, "message": _insert_message(conn, thread_id, user["id"], body)}


def unread_count(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
    owner = _inbox_owner(user)
    if owner is None:
        return 200, {"unread": 0}
    if owner == "student":
        scope, scope_id = "t.student_id = ?", user["id"]
    else:
        scope, scope_id = "t.university_id = ?", school_university_id(user)
    count = conn.execute(
        f"""
        SELECT COUNT(*) FROM messages m JOIN message_threads t ON t.id = m.thread_id
        WHERE {scope} AND {_incoming(owner)} AND m.read_at IS NULL
        """,
        (scope_id,),
    ).fetchone()[0]
    return 200, {"unread": count}
