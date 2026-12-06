"""Career and salary insights aggregated from `career_outcomes`, plus catalog stats."""

import sqlite3
from statistics import median
from typing import Any, Optional

from .i18n import pick_localized


def get_overview(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return headline counts for the home page."""
    row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM universities) AS schools,
            (SELECT COUNT(DISTINCT country_code) FROM universities) AS countries,
            (SELECT COUNT(*) FROM university_categories) AS categories,
            (SELECT COUNT(*) FROM criteria_definitions WHERE is_active = 1) AS criteria,
            (SELECT COUNT(DISTINCT profession_en) FROM career_outcomes) AS professions
        """
    ).fetchone()
    return dict(row)


def _round_salary(value: Optional[float]) -> Optional[int]:
    return None if value is None else int(round(value / 100.0) * 100)


def _append_career_row(grouped: dict[str, dict[str, Any]], r: sqlite3.Row, lang: str) -> None:
    item = grouped.setdefault(
        r["profession_en"],
        {
            "profession": pick_localized(r, "profession", lang),
            "sector": r["sector"],
            "_starts": [],
            "_fives": [],
            "_emps": [],
            "companies": [],
            "schools": [],
        },
    )
    if r["salary_start_eur"] is not None:
        item["_starts"].append(float(r["salary_start_eur"]))
    if r["salary_5y_eur"] is not None:
        item["_fives"].append(float(r["salary_5y_eur"]))
    if r["employment_rate_6m"] is not None:
        item["_emps"].append(float(r["employment_rate_6m"]))
    item["companies"].append(
        {
            "name": r["company_name"],
            "country_code": r["country_code"],
            "salary_start_eur": _round_salary(r["salary_start_eur"]),
            "salary_5y_eur": _round_salary(r["salary_5y_eur"]),
        }
    )
    if all(s["id"] != r["uni_id"] for s in item["schools"]):
        item["schools"].append(
            {
                "id": r["uni_id"],
                "name": pick_localized(r, "name", lang),
                "city": r["city"],
                "country_code": r["country_code"],
            }
        )


def _finalize_career_group(item: dict[str, Any]) -> dict[str, Any]:
    starts, fives, emps = item.pop("_starts"), item.pop("_fives"), item.pop("_emps")
    item["salary_start_median_eur"] = _round_salary(median(starts)) if starts else None
    item["salary_5y_median_eur"] = _round_salary(median(fives)) if fives else None
    item["employment_rate_6m"] = round(median(emps)) if emps else None
    return item


def list_careers(
    conn: sqlite3.Connection,
    lang: str,
    sector: Optional[str] = None,
    query_text: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Group career outcomes by profession with salary medians, companies and schools."""
    sql = """
        SELECT co.*, u.id AS uni_id, u.name_en, u.name_fr, u.city, u.country_code
        FROM career_outcomes co
        JOIN universities u ON u.id = co.university_id
        WHERE 1 = 1
    """
    params: list[Any] = []
    if sector:
        sql += " AND co.sector = ?"
        params.append(sector.strip().lower())
    if query_text:
        like = f"%{query_text.strip()}%"
        sql += " AND (co.profession_en LIKE ? OR co.profession_fr LIKE ? OR co.company_name LIKE ?)"
        params.extend([like, like, like])
    sql += " ORDER BY co.profession_en ASC, co.salary_start_eur DESC"

    grouped: dict[str, dict[str, Any]] = {}
    for r in conn.execute(sql, params).fetchall():
        _append_career_row(grouped, r, lang)

    careers = [_finalize_career_group(item) for item in grouped.values()]
    careers.sort(key=lambda c: c["salary_start_median_eur"] or 0, reverse=True)
    return careers
