"""HTTP routes for applications, the school space and messaging.

``handle`` returns ``(status, body)`` for a route of this module and None for any other path, so
main.py can fall through to its own 404.
"""

import re
import sqlite3
from typing import Any, Mapping, Optional

from . import messaging_service, school_service, sponsor_service
from .i18n import msg

APPLICATION_WITHDRAW = re.compile(r"^/api/applications/(\d+)/withdraw$")
SCHOOL_STUDENT = re.compile(r"^/api/school/students/(\d+)$")
THREAD = re.compile(r"^/api/messages/threads/(\d+)$")
THREAD_MESSAGES = re.compile(r"^/api/messages/threads/(\d+)/messages$")
_PATH_ADMIN_SCHOOLS = "/api/admin/schools"

Response = tuple[int, dict[str, Any]]


def _query_int(query: Mapping[str, list[str]], key: str) -> Optional[int]:
    raw = query.get(key, [None])[0]
    return school_service.as_int(raw) if raw is not None else None


def _get(conn, path: str, query, user, lang: str) -> Optional[Response]:
    if path == "/api/applications/mine":
        return school_service.list_my_applications(conn, user, lang)
    if path == "/api/school/overview":
        return school_service.overview(conn, user, lang)
    if path == "/api/school/sponsorship":
        return sponsor_service.school_status(conn, user, lang)
    if path == "/api/school/students":
        return school_service.list_students(conn, user, query, lang)
    if m := SCHOOL_STUDENT.match(path):
        return school_service.student_profile(conn, user, int(m.group(1)), lang)
    if path == "/api/messages/threads":
        return messaging_service.list_threads(conn, user, lang)
    if m := THREAD.match(path):
        return messaging_service.get_thread(conn, user, int(m.group(1)), _query_int(query, "before_id"), lang)
    if path == "/api/messages/unread":
        return messaging_service.unread_count(conn, user, lang)
    if path == _PATH_ADMIN_SCHOOLS:
        if user.get("role") != "admin":
            return 403, {"error": msg("forbidden", lang)}
        return school_service.list_school_accounts(conn, query, lang)
    return None


def _post(conn, path: str, payload, user, lang: str) -> Optional[Response]:
    if path == "/api/applications":
        return school_service.apply_to_university(conn, user, payload, lang)
    if m := APPLICATION_WITHDRAW.match(path):
        return school_service.withdraw_application(conn, user, int(m.group(1)), lang)
    if path == "/api/school/sponsorship":
        return sponsor_service.activate(conn, user, payload, lang)
    if path == "/api/school/sponsorship/cancel":
        return sponsor_service.cancel(conn, user, lang)
    if path == "/api/messages":
        return messaging_service.start_thread(conn, user, payload, lang)
    if m := THREAD_MESSAGES.match(path):
        return messaging_service.post_message(conn, user, int(m.group(1)), payload, lang)
    if path == _PATH_ADMIN_SCHOOLS:
        if user.get("role") != "admin":
            return 403, {"error": msg("forbidden", lang)}
        return school_service.create_school_account(
            conn,
            str(payload.get("email", "")),
            str(payload.get("password", "")),
            payload.get("university_id"),
            str(payload.get("full_name", "")),
            lang,
        )
    return None


def _put(conn, path: str, payload, user, lang: str) -> Optional[Response]:
    if m := SCHOOL_STUDENT.match(path):
        return school_service.set_status(conn, user, int(m.group(1)), payload, lang)
    return None


def handle(
    conn: sqlite3.Connection,
    method: str,
    path: str,
    query: Mapping[str, list[str]],
    payload: Optional[Mapping[str, Any]],
    user: Optional[Mapping[str, Any]],
    lang: str,
) -> Optional[Response]:
    if not path.startswith(("/api/applications", "/api/school/", "/api/messages", _PATH_ADMIN_SCHOOLS)):
        return None
    if user is None:
        return 401, {"error": msg("unauthorized", lang)}
    if method == "GET":
        return _get(conn, path, query, user, lang)
    if method == "POST":
        return _post(conn, path, payload or {}, user, lang)
    if method == "PUT":
        return _put(conn, path, payload or {}, user, lang)
    return None
