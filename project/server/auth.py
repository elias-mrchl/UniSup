"""Token-based authentication and user account management."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import math
import secrets
import sqlite3
import threading
import time
from typing import Any, Mapping, Optional

from . import config
from .countries import normalize_country
from .forbidden_words import find_forbidden_word
from .i18n import msg, normalize_lang

PBKDF2_ITERATIONS = 120_000
MAX_PASSWORD_LENGTH = 256
MAX_NAME_LENGTH = 120
MAX_CITY_LENGTH = 120
_DUMMY_SALT = "0" * 32
_MAX_FAILED_LOGINS = 10
_LOCKOUT_WINDOW_SECONDS = 300
_SELECT_USER_BY_ID = "SELECT * FROM users WHERE id = ?"
_FAILED_LOGINS_LOCK = threading.Lock()
_FAILED_LOGINS: dict[str, list[float]] = {}


def _valid_email(email: str) -> bool:
    if len(email) > 254 or any(ch.isspace() for ch in email):
        return False
    local, sep, domain = email.partition("@")
    if not sep or not local or "@" in domain:
        return False
    dot = domain.rfind(".")
    return 0 < dot <= len(domain) - 3


def _is_login_throttled(email: str) -> bool:
    now = time.monotonic()
    cutoff = now - _LOCKOUT_WINDOW_SECONDS
    with _FAILED_LOGINS_LOCK:
        attempts = [ts for ts in _FAILED_LOGINS.get(email, ()) if ts > cutoff]
        if attempts:
            _FAILED_LOGINS[email] = attempts
        else:
            _FAILED_LOGINS.pop(email, None)
        return len(attempts) >= _MAX_FAILED_LOGINS


def _record_failed_login(email: str) -> None:
    now = time.monotonic()
    cutoff = now - _LOCKOUT_WINDOW_SECONDS
    with _FAILED_LOGINS_LOCK:
        attempts = [ts for ts in _FAILED_LOGINS.get(email, ()) if ts > cutoff]
        attempts.append(now)
        _FAILED_LOGINS[email] = attempts


def _clear_failed_logins(email: str) -> None:
    with _FAILED_LOGINS_LOCK:
        _FAILED_LOGINS.pop(email, None)


def _parse_optional_finite_float(value: Any) -> tuple[bool, Optional[float]]:
    """Parse an optional finite float; returns (is_valid, parsed_value)."""
    if value is None:
        return True, None
    if isinstance(value, bool):
        return False, None
    try:
        parsed = float(value)
    except (ValueError, TypeError):
        return False, None
    if not math.isfinite(parsed):
        return False, None
    return True, parsed


def _hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    )
    return digest.hex()


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _issue_token(conn: sqlite3.Connection, user_id: int) -> tuple[str, str]:
    now = _utc_now()
    conn.execute("DELETE FROM auth_tokens WHERE expires_at <= ?", (now.isoformat(),))
    raw_token = secrets.token_urlsafe(32)
    token_hash = _hash_token(raw_token)
    expires_at = (now + timedelta(seconds=config.TOKEN_TTL_SECONDS)).isoformat()
    conn.execute(
        "INSERT INTO auth_tokens (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (token_hash, user_id, expires_at),
    )
    return raw_token, expires_at


def _serialize_user(row: sqlite3.Row) -> dict[str, Any]:
    raw_ob = row["onboarding_answers_json"] if "onboarding_answers_json" in row.keys() else "{}"
    try:
        ob_answers = json.loads(raw_ob or "{}")
        if not isinstance(ob_answers, dict):
            ob_answers = {}
    except ValueError:
        ob_answers = {}
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "preferred_lang": row["preferred_lang"],
        "grade_avg": row["grade_avg"],
        "budget_max_eur": row["budget_max_eur"],
        "home_country": row["home_country"],
        "home_city": row["home_city"],
        "onboarding_answers": ob_answers,
        "university_id": row["university_id"] if "university_id" in row.keys() else None,
        "created_at": row["created_at"],
    }


def check_credentials(email: str, password: str, lang: str) -> Optional[tuple[int, dict[str, Any]]]:
    """Validate an email/password pair for a new account; returns an error response or None."""
    if not email or not password:
        return 400, {"error": msg("missing_credentials", lang)}
    if not _valid_email(email):
        return 400, {"error": msg("invalid_email", lang)}
    if len(password) < 6:
        return 400, {"error": msg("weak_password", lang)}
    if len(password) > MAX_PASSWORD_LENGTH:
        return 400, {"error": msg("bad_request", lang)}
    return None


def new_password_record(password: str) -> tuple[str, str]:
    """Return (salt, hash) for a new password."""
    salt = secrets.token_hex(16)
    return salt, _hash_password(password, salt)


def register_user(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Create a new user account and issue a bearer token."""
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    invalid = check_credentials(email, password, lang)
    if invalid:
        return invalid

    ok_grade, parsed_grade = _parse_optional_finite_float(payload.get("grade_avg"))
    ok_budget, parsed_budget = _parse_optional_finite_float(payload.get("budget_max_eur"))
    if not ok_grade or not ok_budget:
        return 400, {"error": msg("bad_request", lang)}
    if parsed_grade is not None and not (0.0 <= parsed_grade <= 20.0):
        return 400, {"error": msg("bad_request", lang)}
    if parsed_budget is not None and parsed_budget < 0.0:
        return 400, {"error": msg("bad_request", lang)}

    existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if existing:
        return 409, {"error": msg("email_taken", lang)}

    salt = secrets.token_hex(16)
    pw_hash = _hash_password(password, salt)
    pref_lang = normalize_lang(payload.get("preferred_lang") or lang)
    full_name = str(payload.get("full_name", "")).strip()
    if len(full_name) > MAX_NAME_LENGTH:
        return 400, {"error": msg("bad_request", lang)}
    if find_forbidden_word(conn, full_name):
        return 400, {"error": msg("forbidden_username", lang)}
    home_country = normalize_country(payload.get("home_country", ""))
    home_city = str(payload.get("home_city", "")).strip()
    if len(home_city) > MAX_CITY_LENGTH:
        return 400, {"error": msg("bad_request", lang)}

    cur = conn.execute(
        """
        INSERT INTO users
            (email, password_hash, password_salt, full_name, preferred_lang,
             grade_avg, budget_max_eur, home_country, home_city)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            email,
            pw_hash,
            salt,
            full_name,
            pref_lang,
            parsed_grade,
            parsed_budget,
            home_country,
            home_city,
        ),
    )
    user_id = int(cur.lastrowid)
    token, expires_at = _issue_token(conn, user_id)
    conn.commit()

    user_row = conn.execute(_SELECT_USER_BY_ID, (user_id,)).fetchone()
    return 201, {
        "token": token,
        "token_type": "Bearer",
        "expires_at": expires_at,
        "user": _serialize_user(user_row),
    }


def login_user(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Verify credentials and issue a new bearer token."""
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    if not email or not password:
        return 400, {"error": msg("missing_credentials", lang)}
    if _is_login_throttled(email):
        return 429, {"error": msg("rate_limited", lang)}
    if len(password) > MAX_PASSWORD_LENGTH:
        _record_failed_login(email)
        return 401, {"error": msg("invalid_login", lang)}

    user_row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    if not user_row:
        _hash_password(password, _DUMMY_SALT)
        _record_failed_login(email)
        return 401, {"error": msg("invalid_login", lang)}

    candidate_hash = _hash_password(password, user_row["password_salt"])
    if not hmac.compare_digest(candidate_hash, user_row["password_hash"]):
        _record_failed_login(email)
        return 401, {"error": msg("invalid_login", lang)}

    _clear_failed_logins(email)
    token, expires_at = _issue_token(conn, int(user_row["id"]))
    conn.commit()
    return 200, {
        "token": token,
        "token_type": "Bearer",
        "expires_at": expires_at,
        "user": _serialize_user(user_row),
    }


def _check_password(row: sqlite3.Row, password: str) -> bool:
    if not password or len(password) > MAX_PASSWORD_LENGTH:
        return False
    candidate = _hash_password(password, row["password_salt"])
    return hmac.compare_digest(candidate, row["password_hash"])


def _validate_profile_identity_fields(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
    fields: dict[str, Any],
) -> Optional[tuple[int, dict[str, Any]]]:
    if "full_name" in payload:
        name = str(payload.get("full_name") or "").strip()
        if len(name) > MAX_NAME_LENGTH:
            return 400, {"error": msg("bad_request", lang)}
        if find_forbidden_word(conn, name):
            return 400, {"error": msg("forbidden_username", lang)}
        fields["full_name"] = name
    if "email" in payload:
        email = str(payload.get("email") or "").strip().lower()
        if not _valid_email(email):
            return 400, {"error": msg("invalid_email", lang)}
        if conn.execute("SELECT id FROM users WHERE email = ? AND id != ?", (email, user_id)).fetchone():
            return 409, {"error": msg("email_taken", lang)}
        fields["email"] = email
    return None


def _parse_profile_updates(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[Optional[dict[str, Any]], Optional[tuple[int, dict[str, Any]]]]:
    fields: dict[str, Any] = {}
    if err := _validate_profile_identity_fields(conn, user_id, payload, lang, fields):
        return None, err
    if "home_country" in payload:
        fields["home_country"] = normalize_country(payload.get("home_country") or "")
    if "home_city" in payload:
        city = str(payload.get("home_city") or "").strip()
        if len(city) > MAX_CITY_LENGTH:
            return None, (400, {"error": msg("bad_request", lang)})
        fields["home_city"] = city
    if "preferred_lang" in payload:
        fields["preferred_lang"] = normalize_lang(payload.get("preferred_lang"))
    return fields, None


def update_profile(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Update the editable personal fields; fields absent from the payload are left as they are."""
    fields, error = _parse_profile_updates(conn, user_id, payload, lang)
    if error:
        return error

    if fields:
        assignments = ", ".join(f"{col} = ?" for col in fields)
        conn.execute(f"UPDATE users SET {assignments} WHERE id = ?", (*fields.values(), user_id))
        conn.commit()

    row = conn.execute(_SELECT_USER_BY_ID, (user_id,)).fetchone()
    return 200, {"user": _serialize_user(row)}


def change_password(
    conn: sqlite3.Connection,
    user_id: int,
    current_token: str,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Replace the password and sign out every other session of this user."""
    row = conn.execute(_SELECT_USER_BY_ID, (user_id,)).fetchone()
    if not _check_password(row, str(payload.get("current_password") or "")):
        return 403, {"error": msg("wrong_password", lang)}

    new_password = str(payload.get("new_password") or "")
    if len(new_password) < 6:
        return 400, {"error": msg("weak_password", lang)}
    if len(new_password) > MAX_PASSWORD_LENGTH:
        return 400, {"error": msg("bad_request", lang)}

    salt = secrets.token_hex(16)
    conn.execute(
        "UPDATE users SET password_hash = ?, password_salt = ? WHERE id = ?",
        (_hash_password(new_password, salt), salt, user_id),
    )
    conn.execute(
        "DELETE FROM auth_tokens WHERE user_id = ? AND token_hash != ?",
        (user_id, _hash_token(current_token)),
    )
    conn.commit()
    return 200, {"ok": True}


def delete_account(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Delete the user; tokens and preferences go with it (ON DELETE CASCADE)."""
    row = conn.execute(_SELECT_USER_BY_ID, (user_id,)).fetchone()
    if not _check_password(row, str(payload.get("password") or "")):
        return 403, {"error": msg("wrong_password", lang)}
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    return 200, {"ok": True}


def logout_user(conn: sqlite3.Connection, token: str, lang: str) -> tuple[int, dict[str, Any]]:
    """Revoke the active bearer token."""
    token_hash = _hash_token(token)
    conn.execute("DELETE FROM auth_tokens WHERE token_hash = ?", (token_hash,))
    conn.commit()
    return 200, {"message": msg("logged_out", lang)}


def extract_bearer_token(headers: Mapping[str, str]) -> Optional[str]:
    """Extract bearer token from Authorization HTTP header."""
    auth_header = headers.get("Authorization") or headers.get("authorization") or ""
    parts = auth_header.strip().split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def get_user_by_token(conn: sqlite3.Connection, token: Optional[str]) -> Optional[dict[str, Any]]:
    """Resolve and validate bearer token; return user dict or None."""
    if not token:
        return None
    token_hash = _hash_token(token)
    row = conn.execute(
        """
        SELECT u.*, t.expires_at
        FROM auth_tokens t
        JOIN users u ON u.id = t.user_id
        WHERE t.token_hash = ?
        """,
        (token_hash,),
    ).fetchone()
    if not row:
        return None
    try:
        expires_at = datetime.fromisoformat(row["expires_at"])
    except ValueError:
        return None
    if expires_at <= _utc_now():
        conn.execute("DELETE FROM auth_tokens WHERE token_hash = ?", (token_hash,))
        conn.commit()
        return None
    return _serialize_user(row)

