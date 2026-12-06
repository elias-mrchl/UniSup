"""School accounts: student applications and the school's view of its applicants.

A student's application is also their consent to share a profile with that university's school
accounts; withdrawing it takes the profile back. Schools never see emails or other universities'
applicants.
"""

import json
import sqlite3
from typing import Any, Mapping, Optional

from . import auth
from .i18n import msg, pick_localized
from .textnorm import fold, query_tokens

ACTIVE_STATUSES = ("applied", "accepted", "rejected")
# School accounts read students' profiles, so they get a stricter minimum than student accounts.
MIN_SCHOOL_PASSWORD_LEN = 10
MAX_PROGRAM_LEN = 120
MAX_PAGE_SIZE = 100

# Onboarding answers a school may read: study wishes, not housing, aid or lifestyle choices.
SHARED_ANSWER_KEYS = (
    "fields",
    "diplomas",
    "countries",
    "target_cities",
    "tuition_range",
    "sector",
    "distance_pref",
    "grade_range",
)


def school_university_id(user: Optional[Mapping[str, Any]]) -> Optional[int]:
    if user and user.get("role") == "school" and user.get("university_id"):
        return int(user["university_id"])
    return None


def as_int(value: Any) -> Optional[int]:
    """Strict integer from JSON or a query string (booleans and floats are rejected)."""
    if isinstance(value, bool) or isinstance(value, float):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def create_school_account(
    conn: sqlite3.Connection,
    email: str,
    password: str,
    university_id: Any,
    full_name: str,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    email = email.strip().lower()
    invalid = auth.check_credentials(email, password, lang)
    if invalid:
        return invalid
    if len(password) < MIN_SCHOOL_PASSWORD_LEN:
        return 400, {"error": msg("weak_password", lang)}
    uni_id = as_int(university_id)
    uni = conn.execute("SELECT id, name_en FROM universities WHERE id = ?", (uni_id,)).fetchone() if uni_id else None
    if not uni:
        return 404, {"error": msg("not_found", lang)}
    salt, pw_hash = auth.new_password_record(password)
    try:
        cur = conn.execute(
            """
            INSERT INTO users (email, password_hash, password_salt, full_name, role, university_id)
            VALUES (?, ?, ?, ?, 'school', ?)
            """,
            (email, pw_hash, salt, full_name.strip()[:120], uni["id"]),
        )
    except sqlite3.IntegrityError:
        return 409, {"error": msg("account_exists", lang)}
    conn.commit()
    return 201, {
        "school_account": {
            "id": cur.lastrowid,
            "email": email,
            "university_id": uni["id"],
            "university": uni["name_en"],
        }
    }


def list_school_accounts(
    conn: sqlite3.Connection,
    query: Mapping[str, list[str]],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """School accounts with their university, for the admin console (never any credential)."""
    limit = max(1, min(as_int(query.get("limit", ["50"])[0]) or 50, MAX_PAGE_SIZE))
    offset = max(0, as_int(query.get("offset", ["0"])[0]) or 0)
    tokens = query_tokens(query.get("q", [""])[0])
    rows = conn.execute(
        """
        SELECT u.id, u.email, u.full_name, u.created_at,
               un.id AS university_id, un.name_en, un.name_fr, un.city, un.country_code
        FROM users u JOIN universities un ON un.id = u.university_id
        WHERE u.role = 'school'
        ORDER BY u.id DESC
        """
    ).fetchall()
    if tokens:
        rows = [
            r for r in rows
            if all(t in fold(f"{r['email']} {r['full_name']} {r['name_en']} {r['name_fr']} {r['city']}") for t in tokens)
        ]
    accounts = [
        {
            "id": r["id"],
            "email": r["email"],
            "full_name": r["full_name"],
            "created_at": r["created_at"],
            "university": {
                "id": r["university_id"],
                "name": pick_localized(r, "name", lang),
                "city": r["city"],
                "country_code": r["country_code"],
            },
        }
        for r in rows[offset : offset + limit]
    ]
    return 200, {"school_accounts": accounts, "total_count": len(rows), "limit": limit, "offset": offset}


# ---- student side -------------------------------------------------------------------------------


def _unread_from_school(conn: sqlite3.Connection, student_id: int, university_id: int) -> int:
    return conn.execute(
        """
        SELECT COUNT(*) FROM messages m JOIN message_threads t ON t.id = m.thread_id
        WHERE t.student_id = ? AND t.university_id = ? AND m.sender_id != ? AND m.read_at IS NULL
        """,
        (student_id, university_id, student_id),
    ).fetchone()[0]


def _application_view(conn: sqlite3.Connection, row: sqlite3.Row, lang: str) -> dict[str, Any]:
    school_available = conn.execute(
        "SELECT 1 FROM users WHERE role = 'school' AND university_id = ? LIMIT 1", (row["university_id"],)
    ).fetchone()
    return {
        "id": row["id"],
        "status": row["status"],
        "program": row["program"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "university": {
            "id": row["university_id"],
            "name": pick_localized(row, "name", lang),
            "city": row["city"],
            "country_code": row["country_code"],
        },
        "school_available": bool(school_available),
        "unread_messages": _unread_from_school(conn, row["student_id"], row["university_id"]),
    }


def _load_application(conn: sqlite3.Connection, app_id: int) -> Optional[sqlite3.Row]:
    return conn.execute(
        """
        SELECT a.*, u.name_en, u.name_fr, u.city, u.country_code
        FROM applications a JOIN universities u ON u.id = a.university_id
        WHERE a.id = ?
        """,
        (app_id,),
    ).fetchone()


def apply_to_university(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    if user.get("role") != "student":
        return 403, {"error": msg("student_only", lang)}
    uni_id = as_int(payload.get("university_id"))
    if uni_id is None:
        return 400, {"error": msg("bad_request", lang)}
    if payload.get("share_profile") is not True:
        return 400, {"error": msg("consent_required", lang)}
    if not conn.execute("SELECT 1 FROM universities WHERE id = ?", (uni_id,)).fetchone():
        return 404, {"error": msg("not_found", lang)}
    program = str(payload.get("program") or "").strip()[:MAX_PROGRAM_LEN]

    existing = conn.execute(
        "SELECT id, status FROM applications WHERE student_id = ? AND university_id = ?", (user["id"], uni_id)
    ).fetchone()
    if existing and existing["status"] != "withdrawn":
        return 200, {"application": _application_view(conn, _load_application(conn, existing["id"]), lang)}
    if existing:
        conn.execute(
            """
            UPDATE applications
            SET status = 'applied', program = ?, consent_at = datetime('now'), updated_at = datetime('now')
            WHERE id = ?
            """,
            (program, existing["id"]),
        )
        app_id, code = existing["id"], 200
    else:
        cur = conn.execute(
            "INSERT INTO applications (student_id, university_id, program) VALUES (?, ?, ?)",
            (user["id"], uni_id, program),
        )
        app_id, code = cur.lastrowid, 201
    conn.commit()
    return code, {"application": _application_view(conn, _load_application(conn, app_id), lang)}


def list_my_applications(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
    if user.get("role") != "student":
        return 403, {"error": msg("student_only", lang)}
    rows = conn.execute(
        """
        SELECT a.*, u.name_en, u.name_fr, u.city, u.country_code
        FROM applications a JOIN universities u ON u.id = a.university_id
        WHERE a.student_id = ?
        ORDER BY a.updated_at DESC, a.id DESC
        """,
        (user["id"],),
    ).fetchall()
    return 200, {"applications": [_application_view(conn, r, lang) for r in rows]}


def withdraw_application(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    app_id: int,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    if user.get("role") != "student":
        return 403, {"error": msg("student_only", lang)}
    row = _load_application(conn, app_id)
    if not row or row["student_id"] != user["id"]:
        return 404, {"error": msg("not_found", lang)}
    conn.execute(
        "UPDATE applications SET status = 'withdrawn', updated_at = datetime('now') WHERE id = ?", (app_id,)
    )
    conn.commit()
    return 200, {"application": _application_view(conn, _load_application(conn, app_id), lang)}


# ---- school side --------------------------------------------------------------------------------


def _string_list(value: Any, limit: int = 12) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v)[:60] for v in value[:limit] if isinstance(v, (str, int))]


def _answers(raw: str) -> dict[str, Any]:
    try:
        data = json.loads(raw or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _summary(row: sqlite3.Row) -> dict[str, Any]:
    answers = _answers(row["onboarding_answers_json"])
    return {
        "application_id": row["application_id"],
        "student_id": row["student_id"],
        "name": row["full_name"] or f"#{row['student_id']}",
        "status": row["status"],
        "program": row["program"],
        "applied_at": row["applied_at"],
        "home_country": row["home_country"],
        "home_city": row["home_city"],
        "grade_avg": row["grade_avg"],
        "budget_max_eur": row["budget_max_eur"],
        "fields": _string_list(answers.get("fields")),
        "diplomas": _string_list(answers.get("diplomas")),
    }


_STUDENT_COLUMNS = """
    a.id AS application_id, a.status, a.program, a.created_at AS applied_at,
    u.id AS student_id, u.full_name, u.home_country, u.home_city, u.grade_avg, u.budget_max_eur,
    u.onboarding_answers_json
"""


def overview(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("school_only", lang)}
    uni = conn.execute("SELECT * FROM universities WHERE id = ?", (uni_id,)).fetchone()
    if not uni:
        return 404, {"error": msg("not_found", lang)}
    counts = {status: 0 for status in ACTIVE_STATUSES}
    for r in conn.execute(
        "SELECT status, COUNT(*) AS n FROM applications WHERE university_id = ? GROUP BY status", (uni_id,)
    ):
        if r["status"] in counts:
            counts[r["status"]] = r["n"]
    unread = conn.execute(
        """
        SELECT COUNT(*) FROM messages m JOIN message_threads t ON t.id = m.thread_id
        WHERE t.university_id = ? AND m.sender_id = t.student_id AND m.read_at IS NULL
        """,
        (uni_id,),
    ).fetchone()[0]
    return 200, {
        "university": {
            "id": uni["id"],
            "name": pick_localized(uni, "name", lang),
            "city": uni["city"],
            "country_code": uni["country_code"],
        },
        "counts": counts,
        "total_applicants": sum(counts.values()),
        "unread_messages": unread,
    }


def list_students(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    query: Mapping[str, list[str]],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("school_only", lang)}
    status = (query.get("status", [""])[0] or "").strip()
    if status and status not in ACTIVE_STATUSES:
        return 400, {"error": msg("bad_request", lang)}
    limit = max(1, min(as_int(query.get("limit", ["25"])[0]) or 25, MAX_PAGE_SIZE))
    offset = max(0, as_int(query.get("offset", ["0"])[0]) or 0)

    where = "a.university_id = ? AND a.status != 'withdrawn'"
    params: list[Any] = [uni_id]
    if status:
        where += " AND a.status = ?"
        params.append(status)

    tokens = query_tokens(query.get("q", [""])[0])
    if tokens:
        # Names are matched accent-insensitively, so filter in Python and page the matching ids.
        named = conn.execute(
            f"SELECT a.id, u.full_name FROM applications a JOIN users u ON u.id = a.student_id WHERE {where}", params
        ).fetchall()
        ids = [r["id"] for r in named if all(t in fold(r["full_name"]) for t in tokens)]
        total = len(ids)
        page_ids = ids[offset : offset + limit]
        if not page_ids:
            return 200, {"students": [], "total_count": total, "limit": limit, "offset": offset}
        marks = ",".join("?" for _ in page_ids)
        rows = conn.execute(
            f"""
            SELECT {_STUDENT_COLUMNS} FROM applications a JOIN users u ON u.id = a.student_id
            WHERE a.id IN ({marks}) ORDER BY a.created_at DESC, a.id DESC
            """,
            page_ids,
        ).fetchall()
    else:
        total = conn.execute(f"SELECT COUNT(*) FROM applications a WHERE {where}", params).fetchone()[0]
        rows = conn.execute(
            f"""
            SELECT {_STUDENT_COLUMNS} FROM applications a JOIN users u ON u.id = a.student_id
            WHERE {where} ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?
            """,
            params + [limit, offset],
        ).fetchall()

    unread_by_student = {
        r["student_id"]: r["n"]
        for r in conn.execute(
            """
            SELECT t.student_id, COUNT(*) AS n FROM messages m JOIN message_threads t ON t.id = m.thread_id
            WHERE t.university_id = ? AND m.sender_id = t.student_id AND m.read_at IS NULL
            GROUP BY t.student_id
            """,
            (uni_id,),
        )
    }
    students = []
    for row in rows:
        item = _summary(row)
        item["unread_messages"] = unread_by_student.get(row["student_id"], 0)
        students.append(item)
    return 200, {"students": students, "total_count": total, "limit": limit, "offset": offset}


def _fit_for_university(conn: sqlite3.Connection, student: sqlite3.Row, uni_id: int, lang: str) -> Optional[dict]:
    """How the student's saved criteria score this university (same engine as their own suggestions)."""
    from . import search_bridge

    student_user = {
        "id": student["student_id"],
        "grade_avg": student["grade_avg"],
        "budget_max_eur": student["budget_max_eur"],
        "home_country": student["home_country"],
        "home_city": student["home_city"],
    }
    status, body = search_bridge.run_c_search(conn, {"university_ids": [uni_id], "limit": 1}, lang, student_user)
    if status != 200 or not body["results"]:
        return None
    res = body["results"][0]
    return {
        "match_score": res["match_score"],
        "admission_probability": res["admission_probability"],
        "admission_band": res["admission_band"],
        "distance_km": res.get("distance_km"),
    }


def student_profile(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    app_id: int,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("school_only", lang)}
    row = conn.execute(
        f"""
        SELECT {_STUDENT_COLUMNS} FROM applications a JOIN users u ON u.id = a.student_id
        WHERE a.id = ? AND a.university_id = ? AND a.status != 'withdrawn'
        """,
        (app_id, uni_id),
    ).fetchone()
    if not row:
        return 404, {"error": msg("not_found", lang)}

    answers = _answers(row["onboarding_answers_json"])
    shared = {k: answers[k] for k in SHARED_ANSWER_KEYS if answers.get(k) not in (None, "", [])}
    prefs = conn.execute(
        """
        SELECT d.code, d.name_en, d.name_fr, d.value_type, d.unit,
               p.target_num, p.target_bool, p.target_text, p.weight
        FROM user_preferences p JOIN criteria_definitions d ON d.id = p.criterion_id
        WHERE p.user_id = ? ORDER BY p.weight DESC, d.id ASC LIMIT 15
        """,
        (row["student_id"],),
    ).fetchall()
    thread = conn.execute(
        "SELECT id FROM message_threads WHERE university_id = ? AND student_id = ?", (uni_id, row["student_id"])
    ).fetchone()
    profile = _summary(row)
    profile.update(
        {
            "answers": shared,
            "preferences": [
                {
                    "code": p["code"],
                    "name": pick_localized(p, "name", lang),
                    "unit": p["unit"],
                    "target": p["target_bool"] if p["value_type"] == "boolean" else (
                        p["target_text"] if p["value_type"] == "enum" else p["target_num"]
                    ),
                    "weight": p["weight"],
                }
                for p in prefs
            ],
            "fit": _fit_for_university(conn, row, uni_id, lang),
            "thread_id": thread["id"] if thread else None,
        }
    )
    return 200, {"student": profile}


def set_status(
    conn: sqlite3.Connection,
    user: Mapping[str, Any],
    app_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("school_only", lang)}
    new_status = payload.get("status")
    if new_status not in ACTIVE_STATUSES:
        return 400, {"error": msg("bad_request", lang)}
    done = conn.execute(
        """
        UPDATE applications SET status = ?, updated_at = datetime('now')
        WHERE id = ? AND university_id = ? AND status != 'withdrawn'
        """,
        (new_status, app_id, uni_id),
    )
    if done.rowcount == 0:
        return 404, {"error": msg("not_found", lang)}
    conn.commit()
    return 200, {"application_id": app_id, "status": new_status}
