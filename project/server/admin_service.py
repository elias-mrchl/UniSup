"""Admin dashboard queries, user role management, and university moderation."""

from __future__ import annotations

import secrets
import sqlite3
import sys
from typing import Any

from . import auth, db, gov_api_service
from .i18n import msg

ALLOWED_ROLES = ("student", "admin")
DEFAULT_ADMIN_EMAIL = "admin@unisup.eu"
DEFAULT_ADMIN_HASH = "7b202846e8241ae1a06b8a368be3b00342f3ef4b217e1bdd3859043757c5f7d7"
DEFAULT_ADMIN_SALT = "e7954882568754bc2e26a2d977ac25df"


def ensure_default_admin(conn: sqlite3.Connection) -> None:
    """Create or update the default admin account on live/seeded databases."""
    conn.execute(
        """
        INSERT INTO users (email, password_hash, password_salt, full_name, role, preferred_lang)
        VALUES (?, ?, ?, 'Admin', 'admin', 'fr')
        ON CONFLICT(email) DO UPDATE SET
            role = 'admin',
            password_hash = excluded.password_hash,
            password_salt = excluded.password_salt
        """,
        (DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_HASH, DEFAULT_ADMIN_SALT),
    )
    conn.commit()


def get_admin_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return high-level counts across users, universities, criteria, and Parcoursup."""
    user_rows = conn.execute(
        "SELECT role, COUNT(*) AS cnt FROM users GROUP BY role"
    ).fetchall()
    by_role = {str(r["role"]): int(r["cnt"]) for r in user_rows}

    uni_rows = conn.execute(
        "SELECT COALESCE(NULLIF(source, ''), 'curated') AS src, COUNT(*) AS cnt FROM universities GROUP BY src"
    ).fetchall()
    by_source = {str(r["src"]): int(r["cnt"]) for r in uni_rows}

    criteria_count = conn.execute("SELECT COUNT(*) FROM criteria_definitions").fetchone()[0]
    psup = gov_api_service.get_parcoursup_sync_status(conn)

    return {
        "users_total": sum(by_role.values()),
        "admins_count": by_role.get("admin", 0),
        "students_count": by_role.get("student", 0),
        "universities_total": sum(by_source.values()),
        "universities_by_source": by_source,
        "criteria_count": int(criteria_count),
        "parcoursup": psup,
    }


def list_users(
    conn: sqlite3.Connection,
    *,
    q: str | None = None,
    limit: int = 25,
    offset: int = 0,
) -> dict[str, Any]:
    """List users without exposing password hashes or tokens."""
    clauses = ["1 = 1"]
    params: list[Any] = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(email LIKE ? OR full_name LIKE ? OR home_country LIKE ? OR home_city LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = " AND ".join(clauses)
    total = conn.execute(f"SELECT COUNT(*) FROM users WHERE {where_sql}", params).fetchone()[0]
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))

    rows = conn.execute(
        f"""
        SELECT id, email, full_name, role, university_id, preferred_lang, home_country, home_city, created_at
        FROM users
        WHERE {where_sql}
        ORDER BY CASE WHEN role = 'admin' THEN 0 ELSE 1 END, id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, safe_limit, safe_offset],
    ).fetchall()

    return {
        "total_count": int(total),
        "limit": safe_limit,
        "offset": safe_offset,
        "users": [dict(r) for r in rows],
    }


def update_user_role(
    conn: sqlite3.Connection,
    *,
    target_user_id: int,
    new_role: str,
    actor_user_id: int,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Promote or demote a user role while preventing self-demotion."""
    role = str(new_role or "").strip().lower()
    if role not in ALLOWED_ROLES:
        return 400, {"error": msg("bad_request", lang)}

    row = conn.execute(
        "SELECT id, email, full_name, role, preferred_lang, home_country, home_city, created_at FROM users WHERE id = ?",
        (target_user_id,),
    ).fetchone()
    if not row:
        return 404, {"error": msg("not_found", lang)}

    if target_user_id == actor_user_id and role != "admin":
        return 400, {"error": "Cannot remove your own admin role"}
    if row["role"] == "school":
        return 403, {"error": msg("forbidden", lang)}  # school accounts are managed from their own admin tab

    conn.execute("UPDATE users SET role = ? WHERE id = ?", (role, target_user_id))
    conn.commit()

    updated = conn.execute(
        "SELECT id, email, full_name, role, preferred_lang, home_country, home_city, created_at FROM users WHERE id = ?",
        (target_user_id,),
    ).fetchone()
    return 200, {"user": dict(updated)}


def delete_university(
    conn: sqlite3.Connection,
    university_id: int,
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Delete a university by ID."""
    cur = conn.execute("DELETE FROM universities WHERE id = ?", (university_id,))
    if cur.rowcount == 0:
        return 404, {"error": msg("not_found", lang)}
    conn.commit()
    return 200, {"deleted": True, "id": university_id}


def ensure_admin_user(
    conn: sqlite3.Connection,
    email: str,
    password: str,
    full_name: str = "Admin",
) -> dict[str, Any]:
    """Create an admin account or promote an existing user to admin."""
    clean_email = email.strip().lower()
    existing = conn.execute("SELECT id, email, role FROM users WHERE email = ?", (clean_email,)).fetchone()
    if existing:
        conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (existing["id"],))
        conn.commit()
        return {"id": existing["id"], "email": clean_email, "role": "admin", "created": False}

    salt = secrets.token_hex(16)
    pw_hash = auth._hash_password(password, salt)
    cur = conn.execute(
        """
        INSERT INTO users (email, password_hash, password_salt, full_name, role, preferred_lang)
        VALUES (?, ?, ?, ?, 'admin', 'en')
        """,
        (clean_email, pw_hash, salt, full_name.strip() or "Admin"),
    )
    conn.commit()
    return {"id": int(cur.lastrowid), "email": clean_email, "role": "admin", "created": True}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python3 -m project.server.admin_service <email> <password> [full_name]")
        raise SystemExit(1)
    arg_email = sys.argv[1]
    arg_password = sys.argv[2]
    arg_name = sys.argv[3] if len(sys.argv) > 3 else "Admin"
    db.init_db(seed_universities=False)
    with db.get_connection() as connection:
        info = ensure_admin_user(connection, arg_email, arg_password, arg_name)
    print(f"Admin ready: {info['email']} (id={info['id']}, created={info['created']})")
