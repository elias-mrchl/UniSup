"""University categories, directory queries, and detail endpoints."""

import json
import math
import re
import sqlite3
from typing import Any, Mapping, Optional
from urllib.parse import urlparse

from . import places
from .countries import normalize_country
from .eu_registry import search_text_for
from .gov_api_service import format_parcoursup_row
from .i18n import msg, pick_localized
from .textnorm import fold, query_tokens

MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 50
_SLUG_RE = re.compile(r"^[a-z0-9-]{1,120}$")


def _as_bool(value: Any) -> bool:
    """Interpret JSON booleans and the strings forms clients sometimes send."""
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _valid_coords(lat: Any, lon: Any) -> Optional[tuple[float, float]]:
    try:
        la, lo = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if math.isfinite(la) and math.isfinite(lo) and -90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0:
        return la, lo
    return None


def _is_valid_http_url(raw: str) -> bool:
    if not raw:
        return True
    parsed = urlparse(raw)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def list_categories(conn: sqlite3.Connection, lang: str) -> list[dict[str, Any]]:
    """Return all EU higher-education university categories."""
    rows = conn.execute(
        "SELECT * FROM university_categories ORDER BY id ASC"
    ).fetchall()
    return [
        {
            "id": r["id"],
            "code": r["code"],
            "name": pick_localized(r, "name", lang),
            "name_en": r["name_en"],
            "name_fr": r["name_fr"],
            "description": pick_localized(r, "description", lang),
        }
        for r in rows
    ]


def _university_summary(r: sqlite3.Row, lang: str) -> dict[str, Any]:
    return {
        "id": r["id"],
        "slug": r["slug"],
        "name": pick_localized(r, "name", lang),
        "name_en": r["name_en"],
        "name_fr": r["name_fr"],
        "country_code": r["country_code"],
        "city": r["city"],
        "region": r["region"],
        "lat": r["lat"],
        "lon": r["lon"],
        "category_id": r["category_id"],
        "category_code": r["category_code"],
        "category_name": pick_localized(r, "cat", lang),
        "is_public": bool(r["is_public"]) if r["sector_known"] else None,
        "sector_known": bool(r["sector_known"]),
        "source": r["source"],
        # Unknown admission statistics are reported as null, never as a made-up 50 %.
        "has_admission_data": bool(r["has_admission_data"]),
        "acceptance_rate": r["acceptance_rate"] if r["has_admission_data"] else None,
        "min_grade": r["min_grade"] if r["has_admission_data"] else None,
        "tuition_annual_eur": r["tuition_annual_eur"],
        "tuition_is_estimate": bool(r["tuition_is_estimate"]),
        "students": r["students"],
        "website": r["website"],
        "summary": pick_localized(r, "summary", lang),
    }


def list_universities(
    conn: sqlite3.Connection,
    lang: str,
    category_id: Optional[int] = None,
    country_code: Optional[str] = None,
    is_public: Optional[int] = None,
    query_text: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """Filtered, paginated university directory. Returns ``(page, total_matching)``.

    Text search is accent/case-insensitive and token based ("zurich" finds
    "Universität Zürich"); it also matches the stored city and region.
    """
    where = ["1 = 1"]
    params: list[Any] = []
    if category_id is not None:
        where.append("u.category_id = ?")
        params.append(category_id)
    if country_code:
        cc = normalize_country(country_code) or country_code.strip().upper()
        where.append("UPPER(u.country_code) = ?")
        params.append(cc)
    if is_public is not None:
        where.append("u.is_public = ? AND u.sector_known = 1")
        params.append(is_public)
    for tok in query_tokens(query_text):
        where.append("(' ' || u.search_text || ' ') LIKE ?")
        params.append(f"% {tok}%")

    base = (
        "FROM universities u JOIN university_categories c ON c.id = u.category_id WHERE "
        + " AND ".join(where)
    )
    total = int(conn.execute(f"SELECT COUNT(*) {base}", params).fetchone()[0])
    sql = (
        "SELECT u.*, c.code AS category_code, c.name_en AS cat_en, c.name_fr AS cat_fr "
        + base
        + " ORDER BY u.country_code ASC, u.name_en COLLATE NOCASE ASC, u.id ASC"
    )
    page_params = list(params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        page_params.extend([max(1, min(int(limit), MAX_PAGE_SIZE)), max(0, int(offset))])
    rows = conn.execute(sql, page_params).fetchall()
    return [_university_summary(r, lang) for r in rows], total


def get_university_detail(
    conn: sqlite3.Connection,
    uni_id: int,
    lang: str,
) -> Optional[dict[str, Any]]:
    """Fetch full university profile including dynamic criteria, partners, and careers."""
    r = conn.execute(
        """
        SELECT u.*, c.code AS category_code, c.name_en AS cat_en, c.name_fr AS cat_fr
        FROM universities u
        JOIN university_categories c ON c.id = u.category_id
        WHERE u.id = ?
        """,
        (uni_id,),
    ).fetchone()
    if not r:
        return None

    crit_rows = conn.execute(
        """
        SELECT d.id, d.code, d.name_en, d.name_fr, d.value_type, d.unit,
               v.num_value, v.bool_value, v.text_value
        FROM university_criteria_values v
        JOIN criteria_definitions d ON d.id = v.criterion_id
        WHERE v.university_id = ?
        ORDER BY d.group_id ASC, d.id ASC
        """,
        (uni_id,),
    ).fetchall()
    exchanges = conn.execute(
        "SELECT * FROM exchange_agreements WHERE university_id = ? ORDER BY id ASC",
        (uni_id,),
    ).fetchall()
    careers = conn.execute(
        "SELECT * FROM career_outcomes WHERE university_id = ? ORDER BY id ASC",
        (uni_id,),
    ).fetchall()
    psup_rows = conn.execute(
        """
        SELECT * FROM parcoursup_formations
        WHERE university_id = ?
          AND session = COALESCE((SELECT MAX(session) FROM parcoursup_formations), '')
        ORDER BY COALESCE(capacity, 0) DESC, id ASC
        """,
        (uni_id,),
    ).fetchall()

    try:
        field_profile = json.loads(r["field_profile_json"] or "{}")
    except (TypeError, ValueError):
        field_profile = {}
    return {
        **_university_summary(r, lang),
        "field_profile": field_profile if isinstance(field_profile, dict) else {},
        "school_available": conn.execute(
            "SELECT 1 FROM users WHERE role = 'school' AND university_id = ? LIMIT 1", (uni_id,)
        ).fetchone()
        is not None,
        "research_works": r["research_works"],
        "wikidata_id": r["wikidata_id"] or None,
        "ror_id": r["ror_id"] or None,
        "criteria_values": [
            {
                "criterion_id": cr["id"],
                "code": cr["code"],
                "name": pick_localized(cr, "name", lang),
                "value_type": cr["value_type"],
                "unit": cr["unit"],
                "num_value": cr["num_value"],
                "bool_value": None if cr["bool_value"] is None else bool(cr["bool_value"]),
                "text_value": cr["text_value"],
            }
            for cr in crit_rows
        ],
        "exchange_agreements": [dict(ex) for ex in exchanges],
        "career_outcomes": [
            {
                "id": co["id"],
                "profession": pick_localized(co, "profession", lang),
                "sector": co["sector"],
                "company_name": co["company_name"],
                "salary_start_eur": co["salary_start_eur"],
                "salary_5y_eur": co["salary_5y_eur"],
                "employment_rate_6m": co["employment_rate_6m"],
            }
            for co in careers
        ],
        "parcoursup_formations": [format_parcoursup_row(pf) for pf in psup_rows],
    }


def _resolve_category_id(
    conn: sqlite3.Connection, payload: Mapping[str, Any], lang: str
) -> tuple[Optional[int], Optional[tuple[int, dict[str, Any]]]]:
    cat_id = payload.get("category_id")
    cat_code = str(payload.get("category_code", "")).strip().lower()
    if cat_id is None and cat_code:
        cat_row = conn.execute(
            "SELECT id FROM university_categories WHERE code = ?", (cat_code,)
        ).fetchone()
        if not cat_row:
            return None, (404, {"error": msg("category_not_found", lang)})
        cat_id = cat_row["id"]
    elif cat_id is None:
        return None, (400, {"error": msg("category_not_found", lang)})
    try:
        return int(cat_id), None
    except (ValueError, TypeError):
        return None, (400, {"error": msg("bad_request", lang)})


def _parse_university_numbers(
    payload: Mapping[str, Any], lang: str
) -> tuple[Optional[tuple[float, float, float]], Optional[tuple[int, dict[str, Any]]]]:
    try:
        acc_rate = float(payload.get("acceptance_rate", 50.0))
        min_grade = float(payload.get("min_grade", 10.0))
        tuition = float(payload.get("tuition_annual_eur", 0.0))
    except (ValueError, TypeError):
        return None, (400, {"error": msg("bad_request", lang)})
    if not (math.isfinite(acc_rate) and math.isfinite(min_grade) and math.isfinite(tuition)):
        return None, (400, {"error": msg("bad_request", lang)})
    if not (0.0 <= acc_rate <= 100.0) or not (0.0 <= min_grade <= 20.0) or tuition < 0.0:
        return None, (400, {"error": msg("bad_request", lang)})
    return (acc_rate, min_grade, tuition), None


def _coerce_uni_criterion_val(d: sqlite3.Row, val: Any) -> Optional[tuple[Optional[float], Optional[int], Optional[str]]]:
    vtype = d["value_type"]
    if val is None:
        return None, None, None
    if vtype == "numeric":
        try:
            num_val = float(val)
        except (TypeError, ValueError):
            return None
        return (num_val, None, None) if math.isfinite(num_val) else None
    if vtype == "boolean":
        return None, int(_as_bool(val)), None
    if vtype in ("enum", "text"):
        return None, None, str(val)
    return None, None, None


def _insert_university_criteria_values(
    conn: sqlite3.Connection, uni_id: int, crit_values: dict[str, Any], lang: str
) -> Optional[tuple[int, dict[str, Any]]]:
    defs = {
        r["code"]: r
        for r in conn.execute("SELECT id, code, value_type FROM criteria_definitions").fetchall()
    }
    for code, val in crit_values.items():
        d = defs.get(code)
        if not d:
            continue
        coerced = _coerce_uni_criterion_val(d, val)
        if coerced is None:
            conn.rollback()
            return 400, {"error": msg("bad_request", lang)}
        num_val, bool_val, txt_val = coerced
        conn.execute(
            """
            INSERT OR REPLACE INTO university_criteria_values
                (university_id, criterion_id, num_value, bool_value, text_value)
            VALUES (?, ?, ?, ?, ?)
            """,
            (uni_id, d["id"], num_val, bool_val, txt_val),
        )
    return None


def _geolocate_university(
    conn: sqlite3.Connection, uni_id: int, payload: Mapping[str, Any], city: str, country_code: str
) -> None:
    coords = _valid_coords(payload.get("lat"), payload.get("lon"))
    if coords is None:
        hit = places.resolve_home(conn, city, country_code)
        if hit:
            coords = (float(hit["lat"]), float(hit["lon"]))  # type: ignore[arg-type]
    if coords is not None:
        conn.execute("UPDATE universities SET lat = ?, lon = ? WHERE id = ?", (coords[0], coords[1], uni_id))


def _validate_university_create_inputs(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[Optional[dict[str, Any]], Optional[tuple[int, dict[str, Any]]]]:
    slug = str(payload.get("slug", "")).strip().lower()
    name_en = str(payload.get("name_en", "")).strip()
    name_fr = str(payload.get("name_fr") or name_en).strip()
    country_code = normalize_country(payload.get("country_code", ""))
    city = str(payload.get("city", "")).strip()
    website = str(payload.get("website", "")).strip()

    if not _SLUG_RE.fullmatch(slug) or not name_en or not country_code or not city:
        return None, (400, {"error": msg("invalid_university", lang)})
    if len(name_en) > 200 or len(name_fr) > 200 or len(city) > 120:
        return None, (400, {"error": msg("bad_request", lang)})

    int_cat_id, cat_err = _resolve_category_id(conn, payload, lang)
    if cat_err or int_cat_id is None:
        return None, cat_err or (400, {"error": msg("bad_request", lang)})

    metrics, num_err = _parse_university_numbers(payload, lang)
    if len(website) > 500 or not _is_valid_http_url(website):
        return None, (400, {"error": msg("bad_request", lang)})
    if num_err or metrics is None:
        return None, num_err or (400, {"error": msg("bad_request", lang)})

    return {
        "slug": slug, "name_en": name_en, "name_fr": name_fr,
        "country_code": country_code, "city": city, "int_cat_id": int_cat_id,
        "website": website, "metrics": metrics,
    }, None


def create_university(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
) -> tuple[int, dict[str, Any]]:
    """Insert a university and optional dynamic criteria values into SQLite."""
    parsed, err = _validate_university_create_inputs(conn, payload, lang)
    if err or parsed is None:
        return err or (400, {"error": msg("bad_request", lang)})

    city = parsed["city"]
    try:
        cur = conn.execute(
            """
            INSERT INTO universities
                (slug, name_en, name_fr, country_code, city, category_id,
                 is_public, acceptance_rate, min_grade, tuition_annual_eur,
                 website, summary_en, summary_fr, city_norm, search_text, region, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'curated')
            """,
            (
                parsed["slug"], parsed["name_en"], parsed["name_fr"], parsed["country_code"],
                city, parsed["int_cat_id"],
                1 if _as_bool(payload.get("is_public", True)) else 0,
                *parsed["metrics"], parsed["website"],
                str(payload.get("summary_en", ""))[:2000],
                str(payload.get("summary_fr", ""))[:2000],
                fold(city),
                search_text_for(parsed["name_en"], parsed["name_fr"], city, payload.get("region", "")),
                str(payload.get("region", "")).strip()[:120],
            ),
        )
    except sqlite3.IntegrityError:
        return 400, {"error": msg("bad_request", lang)}

    uni_id = int(cur.lastrowid)
    _geolocate_university(conn, uni_id, payload, city, parsed["country_code"])
    crit_values = payload.get("criteria_values")
    if isinstance(crit_values, dict):
        if (crit_err := _insert_university_criteria_values(conn, uni_id, crit_values, lang)) is not None:
            return crit_err

    conn.commit()
    return 201, {"university": get_university_detail(conn, uni_id, lang)}

