"""Paid placement: universities pay to appear in "Sponsorisé" slots, like ads on a search page.

Rules that keep the organic ranking honest:
- Sponsored slots sit *above* the normal results and are always labelled. The ranking itself is
  never changed by money.
- A sponsored school is only shown when it passes the student's own search (same country, city
  radius, field, budget filters): the search is re-run, limited to the paying schools.
- At most ``MAX_SLOTS`` sponsored schools per page.

Payment is simulated in this version: activating a plan records it with a ``SIMULATED-`` reference
and no card data is ever collected.
"""

import secrets
import sqlite3
from typing import Any, Mapping, Optional

from . import search_bridge
from .i18n import msg, pick_localized
from .school_service import as_int, school_university_id

PLANS: dict[str, dict[str, int]] = {
    "month": {"days": 30, "price_eur": 490},
    "quarter": {"days": 90, "price_eur": 1290},
}
MAX_SLOTS = 2
CONTEXTS = frozenset({"matches", "explore", "tutor"})
STATS_DAYS = 30

Response = tuple[int, dict[str, Any]]


def _active_university_ids(conn: sqlite3.Connection) -> list[int]:
    rows = conn.execute(
        """SELECT DISTINCT university_id FROM sponsorships
           WHERE starts_at <= datetime('now') AND ends_at > datetime('now')
           ORDER BY university_id LIMIT 200"""
    ).fetchall()
    return [int(r[0]) for r in rows]


def _is_active(conn: sqlite3.Connection, uni_id: int) -> bool:
    row = conn.execute(
        """SELECT 1 FROM sponsorships
           WHERE university_id = ? AND starts_at <= datetime('now') AND ends_at > datetime('now')""",
        (uni_id,),
    ).fetchone()
    return row is not None


def _log(conn: sqlite3.Connection, uni_ids: list[int], kind: str, context: str) -> None:
    conn.executemany(
        "INSERT INTO sponsor_events (university_id, kind, context) VALUES (?, ?, ?)",
        [(uid, kind, context) for uid in uni_ids],
    )
    conn.commit()


# ---- students: the sponsored slots -------------------------------------------------------


def sponsored(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
    user: Optional[Mapping[str, Any]],
) -> Response:
    """Up to MAX_SLOTS paying schools that pass the same search the student just ran."""
    context = str(payload.get("context", ""))
    if context not in CONTEXTS:
        return 400, {"error": msg("bad_request", lang)}
    search = payload.get("search")
    if search is None:
        search = {}
    if not isinstance(search, dict):
        return 400, {"error": msg("bad_request", lang)}

    preview = payload.get("preview") is True
    ids = _active_university_ids(conn)
    if not ids:
        return _preview(conn, search, lang, user) if preview else (200, {"results": []})

    body = dict(search)
    body["university_ids"] = ids
    body["limit"] = MAX_SLOTS
    status, res = search_bridge.run_c_search(conn, body, lang, user)
    if status != 200:
        return 200, {"results": []}
    results = []
    for item in (res.get("results") or [])[:MAX_SLOTS]:
        item = dict(item)
        item["sponsored"] = True
        results.append(item)
    if results:
        _log(conn, [int(r["id"]) for r in results], "impression", context)
    elif preview:
        return _preview(conn, search, lang, user)
    return 200, {"results": results}


def _preview(conn: sqlite3.Connection, search: Mapping[str, Any], lang: str, user: Optional[Mapping[str, Any]]) -> Response:
    """Demo only (/dev/demo): when no school pays, show what a slot looks like with one school from
    the same search, flagged ``preview`` so the page labels it as an example. Never logged or billed."""
    body = dict(search)
    body.pop("university_ids", None)
    body["limit"] = 6
    status, res = search_bridge.run_c_search(conn, body, lang, user)
    rows = (res.get("results") or []) if status == 200 else []
    if not rows:
        return 200, {"results": []}
    item = dict(rows[min(2, len(rows) - 1)])  # not the #1 organic result, so the slot reads as separate
    item["sponsored"] = True
    item["preview"] = True
    return 200, {"results": [item]}


def record_click(conn: sqlite3.Connection, payload: Mapping[str, Any], lang: str) -> Response:
    uni_id = as_int(payload.get("university_id"))
    context = str(payload.get("context", ""))
    if uni_id is None or context not in CONTEXTS:
        return 400, {"error": msg("bad_request", lang)}
    if _is_active(conn, uni_id):
        _log(conn, [uni_id], "click", context)
    return 200, {"ok": True}


# ---- schools: buy and follow a plan ------------------------------------------------------


def _school_status(conn: sqlite3.Connection, uni_id: int, lang: str) -> dict[str, Any]:
    uni = conn.execute("SELECT * FROM universities WHERE id = ?", (uni_id,)).fetchone()
    active = conn.execute(
        """SELECT MIN(starts_at) AS since, MAX(ends_at) AS until FROM sponsorships
           WHERE university_id = ? AND ends_at > datetime('now')""",
        (uni_id,),
    ).fetchone()
    is_active = bool(active and active["until"])
    counts = {
        row["kind"]: row["n"]
        for row in conn.execute(
            """SELECT kind, COUNT(*) AS n FROM sponsor_events
               WHERE university_id = ? AND created_at >= datetime('now', ?)
               GROUP BY kind""",
            (uni_id, f"-{STATS_DAYS} days"),
        )
    }
    history = [
        {
            "plan": r["plan"],
            "price_eur": r["price_eur"],
            "starts_at": r["starts_at"],
            "ends_at": r["ends_at"],
            "payment_ref": r["payment_ref"],
        }
        for r in conn.execute(
            """SELECT plan, price_eur, starts_at, ends_at, payment_ref FROM sponsorships
               WHERE university_id = ? ORDER BY id DESC LIMIT 10""",
            (uni_id,),
        )
    ]
    return {
        "university": {"id": uni_id, "name": pick_localized(uni, "name", lang) if uni else ""},
        "plans": [{"code": code, **plan} for code, plan in PLANS.items()],
        "active": {"since": active["since"], "until": active["until"]} if is_active else None,
        "stats": {
            "days": STATS_DAYS,
            "impressions": counts.get("impression", 0),
            "clicks": counts.get("click", 0),
        },
        "history": history,
        "payment_simulated": True,
    }


def school_status(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> Response:
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("forbidden", lang)}
    return 200, _school_status(conn, uni_id, lang)


def activate(conn: sqlite3.Connection, user: Mapping[str, Any], payload: Mapping[str, Any], lang: str) -> Response:
    """Simulated checkout: records the plan, no payment is taken. A new plan extends a running one."""
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("forbidden", lang)}
    plan = PLANS.get(str(payload.get("plan", "")))
    if plan is None:
        return 400, {"error": msg("bad_request", lang)}
    row = conn.execute(
        "SELECT MAX(ends_at) FROM sponsorships WHERE university_id = ? AND ends_at > datetime('now')",
        (uni_id,),
    ).fetchone()
    start = row[0] if row and row[0] else None
    conn.execute(
        """INSERT INTO sponsorships (university_id, plan, price_eur, starts_at, ends_at, payment_ref, created_by)
           VALUES (?, ?, ?, COALESCE(?, datetime('now')), datetime(COALESCE(?, datetime('now')), ?), ?, ?)""",
        (
            uni_id,
            str(payload.get("plan")),
            plan["price_eur"],
            start,
            start,
            f"+{plan['days']} days",
            f"SIMULATED-{secrets.token_hex(4).upper()}",
            int(user["id"]),
        ),
    )
    conn.commit()
    return 200, _school_status(conn, uni_id, lang)


def cancel(conn: sqlite3.Connection, user: Mapping[str, Any], lang: str) -> Response:
    """Stop the placement now (the simulated payment means there is nothing to refund)."""
    uni_id = school_university_id(user)
    if uni_id is None:
        return 403, {"error": msg("forbidden", lang)}
    conn.execute(
        "UPDATE sponsorships SET ends_at = datetime('now') WHERE university_id = ? AND ends_at > datetime('now')",
        (uni_id,),
    )
    conn.execute(
        "DELETE FROM sponsorships WHERE university_id = ? AND starts_at > datetime('now')",
        (uni_id,),
    )
    conn.commit()
    return 200, _school_status(conn, uni_id, lang)
