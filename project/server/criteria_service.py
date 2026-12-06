"""Dynamic criteria definitions and user preference management."""

import json
import math
import re
import sqlite3
from typing import Any, Mapping, Optional

from .countries import normalize_country
from .i18n import msg, pick_localized

_CODE_RE = re.compile(r"^[a-z0-9_]{1,64}$")
MAX_ONBOARDING_JSON_BYTES = 32_768
MAX_CITY_LENGTH = 120


def _parse_finite_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val)
    except (ValueError, TypeError):
        return None
    return num if math.isfinite(num) else None


def list_criteria_grouped(conn: sqlite3.Connection, lang: str) -> list[dict[str, Any]]:
    """Return active criteria groups (A-H) and their dynamic criteria definitions."""
    groups = conn.execute(
        "SELECT * FROM criteria_groups ORDER BY sort_order ASC, id ASC"
    ).fetchall()
    criteria = conn.execute(
        """
        SELECT * FROM criteria_definitions
        WHERE is_active = 1
        ORDER BY group_id ASC, id ASC
        """
    ).fetchall()

    by_group: dict[int, list[dict[str, Any]]] = {}
    for row in criteria:
        by_group.setdefault(int(row["group_id"]), []).append(
            {
                "id": row["id"],
                "code": row["code"],
                "name": pick_localized(row, "name", lang),
                "name_en": row["name_en"],
                "name_fr": row["name_fr"],
                "description": pick_localized(row, "description", lang),
                "value_type": row["value_type"],
                "unit": row["unit"],
                "min_val": row["min_val"],
                "max_val": row["max_val"],
                "enum_options": json.loads(row["enum_options_json"] or "[]"),
                "default_weight": row["default_weight"],
                "higher_is_better": row["higher_is_better"],
            }
        )

    return [
        {
            "id": g["id"],
            "code": g["code"],
            "name": pick_localized(g, "name", lang),
            "name_en": g["name_en"],
            "name_fr": g["name_fr"],
            "sort_order": g["sort_order"],
            "criteria": by_group.get(int(g["id"]), []),
        }
        for g in groups
    ]


def _parse_higher_is_better(raw_hib: Any) -> Optional[int]:
    if isinstance(raw_hib, bool):
        return None
    try:
        val = int(raw_hib)
    except (ValueError, TypeError):
        return None
    return val if val in (-1, 0, 1) else None


def _parse_enum_options(raw_opts: Any) -> Optional[list[str]]:
    if raw_opts is None:
        return []
    if isinstance(raw_opts, list) and len(raw_opts) <= 50 and all(isinstance(o, str) and len(o) <= 64 for o in raw_opts):
        return raw_opts
    return None


def _parse_criterion_params(
    payload: Mapping[str, Any], lang: str
) -> tuple[Optional[tuple[Optional[float], Optional[float], float, int, list[str]]], Optional[tuple[int, dict[str, Any]]]]:
    err = (400, {"error": msg("invalid_criterion", lang)})
    min_val = _parse_finite_float(payload.get("min_val"))
    max_val = _parse_finite_float(payload.get("max_val"))
    if (payload.get("min_val") is not None and min_val is None) or (payload.get("max_val") is not None and max_val is None):
        return None, err
    if min_val is not None and max_val is not None and min_val > max_val:
        return None, err

    default_weight = _parse_finite_float(payload.get("default_weight", 1.0))
    higher_is_better = _parse_higher_is_better(payload.get("higher_is_better", 0))
    enum_opts = _parse_enum_options(payload.get("enum_options"))
    if default_weight is None or not (0.0 <= default_weight <= 100.0) or higher_is_better is None or enum_opts is None:
        return None, err

    return (min_val, max_val, default_weight, higher_is_better, enum_opts), None


def create_criterion(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Add a new dynamic criterion definition at runtime without schema changes."""
    group_code = str(payload.get("group_code", "")).strip().upper()
    code = str(payload.get("code", "")).strip().lower()
    name_en = str(payload.get("name_en", "")).strip()
    name_fr = str(payload.get("name_fr", name_en)).strip()
    value_type = str(payload.get("value_type", "numeric")).strip().lower()

    if not group_code or not _CODE_RE.fullmatch(code) or not name_en or len(name_en) > 120 or len(name_fr) > 120:
        return 400, {"error": msg("invalid_criterion", lang)}
    if value_type not in ("numeric", "boolean", "enum", "text"):
        return 400, {"error": msg("invalid_criterion", lang)}

    parsed, err = _parse_criterion_params(payload, lang)
    if err or parsed is None:
        return err or (400, {"error": msg("invalid_criterion", lang)})
    min_val, max_val, default_weight, higher_is_better, enum_opts = parsed

    group_row = conn.execute(
        "SELECT id FROM criteria_groups WHERE code = ?", (group_code,)
    ).fetchone()
    if not group_row:
        return 404, {"error": msg("group_not_found", lang)}

    existing = conn.execute(
        "SELECT id FROM criteria_definitions WHERE code = ?", (code,)
    ).fetchone()
    if existing:
        return 409, {"error": msg("criterion_exists", lang)}

    cur = conn.execute(
        """
        INSERT INTO criteria_definitions
            (group_id, code, name_en, name_fr, description_en, description_fr,
             value_type, unit, min_val, max_val, enum_options_json,
             default_weight, higher_is_better)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            group_row["id"],
            code,
            name_en,
            name_fr,
            str(payload.get("description_en", ""))[:500],
            str(payload.get("description_fr", ""))[:500],
            value_type,
            str(payload.get("unit", ""))[:32],
            min_val,
            max_val,
            json.dumps(enum_opts),
            default_weight,
            higher_is_better,
        ),
    )
    conn.commit()
    created = conn.execute(
        "SELECT * FROM criteria_definitions WHERE id = ?", (cur.lastrowid,)
    ).fetchone()
    return 201, {
        "criterion": {
            "id": created["id"],
            "group_code": group_code,
            "code": created["code"],
            "name": pick_localized(created, "name", lang),
            "value_type": created["value_type"],
            "unit": created["unit"],
            "min_val": created["min_val"],
            "max_val": created["max_val"],
            "enum_options": json.loads(created["enum_options_json"]),
            "default_weight": created["default_weight"],
            "higher_is_better": created["higher_is_better"],
        }
    }


def get_user_preferences(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    """Fetch user's profile search settings and saved dynamic criterion preferences."""
    user = conn.execute(
        "SELECT grade_avg, budget_max_eur, home_country, home_city, onboarding_answers_json FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    try:
        ob_answers = json.loads((user["onboarding_answers_json"] if user else "") or "{}")
        if not isinstance(ob_answers, dict):
            ob_answers = {}
    except ValueError:
        ob_answers = {}
    rows = conn.execute(
        """
        SELECT p.*, d.code, d.value_type
        FROM user_preferences p
        JOIN criteria_definitions d ON d.id = p.criterion_id
        WHERE p.user_id = ?
        ORDER BY p.criterion_id ASC
        """,
        (user_id,),
    ).fetchall()
    return {
        "grade_avg": user["grade_avg"] if user else None,
        "budget_max_eur": user["budget_max_eur"] if user else None,
        "home_country": user["home_country"] if user else "",
        "home_city": user["home_city"] if user else "",
        "onboarding_answers": ob_answers,
        "preferences": [
            {
                "criterion_id": r["criterion_id"],
                "code": r["code"],
                "value_type": r["value_type"],
                "target_num": r["target_num"],
                "target_bool": None if r["target_bool"] is None else bool(r["target_bool"]),
                "target_text": r["target_text"],
                "weight": r["weight"],
                "min_bound": r["min_bound"],
                "max_bound": r["max_bound"],
            }
            for r in rows
        ],
    }


_THRESHOLD_KEYS = ("grade_avg", "budget_max_eur", "home_city", "home_country", "onboarding_answers")


def _parse_bounded_float(value: Any, *, min_val: float, max_val: Optional[float] = None) -> tuple[bool, Optional[float]]:
    if value is None:
        return True, None
    parsed = _parse_finite_float(value)
    if parsed is None or parsed < min_val or (max_val is not None and parsed > max_val):
        return False, None
    return True, parsed


def _save_user_thresholds(
    conn: sqlite3.Connection, user_id: int, payload: Mapping[str, Any], lang: str
) -> Optional[tuple[int, dict[str, Any]]]:
    if not any(k in payload for k in _THRESHOLD_KEYS):
        return None
    ok_g, parsed_grade = _parse_bounded_float(payload.get("grade_avg"), min_val=0.0, max_val=20.0)
    ok_b, parsed_budget = _parse_bounded_float(payload.get("budget_max_eur"), min_val=0.0)
    if not ok_g or not ok_b:
        return 400, {"error": msg("bad_request", lang)}

    home_city = payload.get("home_city")
    clean_city = str(home_city).strip() if home_city is not None else None
    if clean_city is not None and len(clean_city) > MAX_CITY_LENGTH:
        return 400, {"error": msg("bad_request", lang)}

    ob_raw = payload.get("onboarding_answers")
    ob_json = None
    if ob_raw is not None:
        if not isinstance(ob_raw, dict):
            return 400, {"error": msg("bad_request", lang)}
        ob_json = json.dumps(ob_raw, ensure_ascii=False)
        if len(ob_json.encode("utf-8")) > MAX_ONBOARDING_JSON_BYTES:
            return 400, {"error": msg("bad_request", lang)}

    home_country = payload.get("home_country")
    conn.execute(
        """
        UPDATE users
        SET grade_avg = COALESCE(?, grade_avg),
            budget_max_eur = COALESCE(?, budget_max_eur),
            home_city = COALESCE(?, home_city),
            home_country = COALESCE(?, home_country),
            onboarding_answers_json = COALESCE(?, onboarding_answers_json)
        WHERE id = ?
        """,
        (
            parsed_grade,
            parsed_budget,
            clean_city,
            normalize_country(home_country) if home_country is not None else None,
            ob_json,
            user_id,
        ),
    )
    return None


def _parse_preference_row(
    user_id: int,
    pref: Mapping[str, Any],
    code_map: dict[str, int],
    valid_ids: set[int],
) -> tuple[str, Optional[tuple[Any, ...]]]:
    raw_crit_id = pref.get("criterion_id") or code_map.get(pref.get("code"))
    if not raw_crit_id:
        return "skip", None
    try:
        crit_id = int(raw_crit_id)
    except (ValueError, TypeError):
        return "error", None
    if crit_id not in valid_ids:
        return "skip", None

    ok_t, t_num = _parse_bounded_float(pref.get("target_num"), min_val=-math.inf)
    ok_w, weight = _parse_bounded_float(pref.get("weight", 1.0), min_val=0.0, max_val=100.0)
    ok_min, min_b = _parse_bounded_float(pref.get("min_bound"), min_val=-math.inf)
    ok_max, max_b = _parse_bounded_float(pref.get("max_bound"), min_val=-math.inf)
    if not (ok_t and ok_w and ok_min and ok_max) or weight is None:
        return "error", None

    raw_txt = pref.get("target_text")
    if raw_txt is not None and not isinstance(raw_txt, str):
        return "error", None
    t_bool = pref.get("target_bool")
    t_text = raw_txt.strip()[:120] if isinstance(raw_txt, str) else None
    return "ok", (
        user_id,
        crit_id,
        t_num,
        None if t_bool is None else int(bool(t_bool)),
        t_text,
        weight,
        min_b,
        max_b,
    )


def _save_preference_items(
    conn: sqlite3.Connection, user_id: int, prefs: Any, lang: str
) -> Optional[tuple[int, dict[str, Any]]]:
    if not isinstance(prefs, list) or len(prefs) > 200 or any(not isinstance(p, Mapping) for p in prefs):
        return 400, {"error": msg("bad_request", lang)}
    code_map = {
        r["code"]: r["id"]
        for r in conn.execute("SELECT id, code FROM criteria_definitions").fetchall()
    }
    valid_ids = set(code_map.values())
    conn.execute("DELETE FROM user_preferences WHERE user_id = ?", (user_id,))
    for pref in prefs:
        status, row = _parse_preference_row(user_id, pref, code_map, valid_ids)
        if status == "error":
            return 400, {"error": msg("bad_request", lang)}
        if status != "ok" or row is None:
            continue
        conn.execute(
            """
            INSERT INTO user_preferences
                (user_id, criterion_id, target_num, target_bool, target_text,
                 weight, min_bound, max_bound)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id, criterion_id) DO UPDATE SET
                target_num = excluded.target_num,
                target_bool = excluded.target_bool,
                target_text = excluded.target_text,
                weight = excluded.weight,
                min_bound = excluded.min_bound,
                max_bound = excluded.max_bound
            """,
            row,
        )
    return None


def save_user_preferences(
    conn: sqlite3.Connection,
    user_id: int,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Save user profile thresholds and dynamic criteria weights/targets."""
    err = _save_user_thresholds(conn, user_id, payload, lang)
    if err:
        return err

    prefs = payload.get("preferences")
    if prefs is not None:
        err = _save_preference_items(conn, user_id, prefs, lang)
        if err:
            return err

    conn.commit()
    return 200, {
        "message": msg("preferences_saved", lang),
        "data": get_user_preferences(conn, user_id),
    }

