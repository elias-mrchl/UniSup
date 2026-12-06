"""Client and SQLite sync service for French Government Parcoursup Open Data."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
import os
import re
import sqlite3
from typing import Any
import unicodedata
from urllib.parse import parse_qs, urlparse

import requests

_DATASET_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,120}$")
_YEAR_RE = re.compile(r"^\d{4}$")
_COUNTRY_CODE_RE = re.compile(r"^[A-Za-z]{2}$")
_SQL_AND = " AND "
_SQL_TRUE = "1 = 1"
_PSUP_LABEL = "Parcoursup"


def _odsql_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')

from .eu_registry import _ExistingIndex, geocode_missing_coordinates, refresh_search_columns, search_text_for
from .textnorm import fold

OPENDATA_BASE = "https://data.enseignementsup-recherche.gouv.fr/api/explore/v2.1/catalog/datasets"
PARCOURSUP_DATASET = "fr-esr-parcoursup"
PARCOURSUP_CARTO_DATASET = "fr-esr-cartographie_formations_parcoursup"
PARCOURSUP_APPRENTICE_DATASET = "fr-esr-parcoursup-apprentissage"
PARCOURSUP_SPECIALTY_DATASET = "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-3"

KNOWN_FORMATION_DATASETS = [
    "fr-esr-parcoursup",
    "fr-esr-parcoursup_2024",
    "fr-esr-parcoursup_2023",
    "fr-esr-parcoursup_2022",
    "fr-esr-parcoursup_2021",
    "fr-esr-parcoursup_2020",
    "fr-esr-parcoursup-2019",
    "fr-esr-parcoursup-2018",
]
KNOWN_SPECIALTY_DATASETS = [
    "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-3",
    "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux-2",
    "fr-esr-parcoursup-enseignements-de-specialite-bacheliers-generaux",
]

PARCOURSUP_API_URL = f"{OPENDATA_BASE}/{PARCOURSUP_DATASET}/records/"
PARCOURSUP_EXPORT_URL = f"{OPENDATA_BASE}/{PARCOURSUP_DATASET}/exports/jsonl"
OPENALEX_INSTITUTIONS_URL = "https://api.openalex.org/institutions"


def _auth_headers(api_key: str | None = None) -> dict[str, str]:
    resolved_key = api_key if api_key is not None else os.environ.get("API_KEY")
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if resolved_key:
        headers["Authorization"] = f"Apikey {resolved_key}"
    return headers


def fetch_parcoursup_records(
    *,
    limit: int = 10,
    offset: int = 0,
    lang: str = "fr",
    q: str | None = None,
    where: str | None = None,
    api_key: str | None = None,
    timeout: int = 10,
) -> dict[str, Any]:
    """Fetch records from the Parcoursup OpenDataSoft v2.1 API."""
    params: dict[str, Any] = {
        "lang": lang,
        "limit": max(1, min(int(limit), 100)),
        "offset": max(0, int(offset)),
    }
    clauses: list[str] = []
    if where:
        clauses.append(f"({where})")
    if q:
        safe_q = _odsql_escape(q)
        clauses.append(f'search("{safe_q}")')
    if clauses:
        params["where"] = _SQL_AND.join(clauses)

    response = requests.get(
        PARCOURSUP_API_URL,
        headers=_auth_headers(api_key),
        params=params,
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def fetch_parcoursup_catalog(
    *,
    api_key: str | None = None,
    timeout: int = 15,
) -> list[dict[str, Any]]:
    """Discover all Parcoursup datasets in the OpenDataSoft catalog."""
    response = requests.get(
        OPENDATA_BASE,
        headers=_auth_headers(api_key),
        params={"where": 'search("parcoursup")', "limit": 100},
        timeout=timeout,
    )
    response.raise_for_status()
    items = []
    for ds in response.json().get("results", []):
        did = str(ds.get("dataset_id") or "").strip()
        if not did:
            continue
        meta = ds.get("metas", {}).get("default", {})
        items.append(
            {
                "dataset_id": did,
                "title": str(meta.get("title") or did),
                "records_count": int(meta.get("records_count") or 0),
            }
        )
    return items


def download_all_parcoursup_records(
    *,
    dataset_id: str = PARCOURSUP_DATASET,
    lang: str = "fr",
    where: str | None = None,
    api_key: str | None = None,
    timeout: int = 180,
) -> list[dict[str, Any]]:
    """Stream an entire Parcoursup dataset via the OpenDataSoft JSONL export."""
    if not _DATASET_ID_RE.fullmatch(dataset_id):
        raise ValueError("Invalid Parcoursup dataset_id")
    url = (
        PARCOURSUP_EXPORT_URL
        if dataset_id == PARCOURSUP_DATASET
        else f"{OPENDATA_BASE}/{dataset_id}/exports/jsonl"
    )
    params: dict[str, Any] = {"lang": lang}
    if where:
        params["where"] = where

    with requests.get(
        url,
        headers=_auth_headers(api_key),
        params=params,
        stream=True,
        timeout=timeout,
    ) as response:
        response.raise_for_status()
        return [
            json.loads(line)
            for line in response.iter_lines(decode_unicode=True)
            if line and line.strip()
        ]


def _norm_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value or "")
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = "".join(ch if ch.isalnum() else " " for ch in ascii_only.lower())
    return " ".join(cleaned.split())


def _to_int(val: Any) -> int | None:
    if val is None or val == "":
        return None
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return None


def _to_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_geo(raw_geo: Any) -> tuple[float | None, float | None]:
    if isinstance(raw_geo, dict):
        return _to_float(raw_geo.get("lat")), _to_float(raw_geo.get("lon"))
    if isinstance(raw_geo, str) and "," in raw_geo:
        parts = raw_geo.split(",", 1)
        return _to_float(parts[0].strip()), _to_float(parts[1].strip())
    return None, None


def _has_alternance(rec: dict[str, Any]) -> bool:
    text = f"{rec.get('lib_for_voe_ins', '')} {rec.get('detail_forma', '')}".lower()
    return "apprentissage" in text or "alternance" in text


def _formation_code(rec: dict[str, Any], idx: int) -> str:
    aff = str(rec.get("cod_aff_form") or "").strip()
    if aff:
        return aff
    url = str(rec.get("lien_form_psup") or "").strip()
    if url:
        qs = parse_qs(urlparse(url).query)
        ta = qs.get("g_ta_cod", [None])[0]
        if ta:
            return f"{ta}-{idx}"
    digest = hashlib.sha256(json.dumps(rec, sort_keys=True).encode("utf-8")).hexdigest()[:12]
    return f"h-{digest}"


_INST_KEYWORDS = (
    ("law_political", ("sciences po", "institut d'études politiques", "institut d'etudes politiques")),
    ("agricultural_vet", ("agronom", "vétérinaire", "veterinaire", "lycée agricole", "lycee agricole")),
    ("hospitality_tourism", ("hôtelier", "hotelier", "hôtellerie", "hotellerie", "gastronomie", "tourisme")),
    ("journalism_media", ("journalisme", "audiovisuel", "cinéma", "cinema")),
    ("sports_staps", ("staps",)),
    ("teacher_education", ("inspe", "inspé")),
)

_JOINED_KEYWORDS = (
    ("law_political", ("sciences po", "institut d'études politiques", "institut d'etudes politiques")),
    ("agricultural_vet", ("agronom", "vétérinaire", "veterinaire", "lycée agricole", "lycee agricole")),
    ("hospitality_tourism", ("hôteli", "hoteli", "gastronomie", "tourisme")),
    ("journalism_media", ("journalisme", "audiovisuel", "cinéma", "cinema")),
    ("sports_staps", ("staps",)),
    ("teacher_education", ("inspe", "professorat")),
)


def _match_category_keywords(text: str, rules: tuple[tuple[str, tuple[str, ...]], ...]) -> Optional[str]:
    for code, keywords in rules:
        if any(kw in text for kw in keywords):
            return code
    return None


_DIRECT_DOMINANT_CAT = {
    "Ecole d'Ingénieur": "engineering_school",
    "Ecole de Commerce": "business_school",
    "CPGE": "grande_ecole",
    "BUT": "applied_sciences",
    "PASS": "medical_health",
    "Licence_Las": "medical_health",
    "IFSI": "medical_health",
    "EFTS": "social_work",
}
_BROAD_UNI_EXCLUDES = ("iut", "i.u.t", "inspe", "inspé", "polytech", "antenne")
_ART_FALLBACK_KEYWORDS = ("art", "design", "architecture", "conservatoire", "musique")


def _psup_str(rec: Mapping[str, Any], *keys: str) -> str:
    for key in keys:
        val = rec.get(key)
        if val:
            text = str(val).strip()
            if text:
                return text
    return ""


def _is_broad_university_group(dominant: str, inst_name: str, count: int) -> bool:
    if dominant in ("Licence", "Licence_Las", "PASS") and count >= 5:
        return True
    has_uni_token = "universit" in inst_name or "institut catholique" in inst_name
    return has_uni_token and not any(k in inst_name for k in _BROAD_UNI_EXCLUDES)


def _match_dominant_category(dominant: str, records: list[dict[str, Any]], joined: str) -> Optional[str]:
    if dominant in _DIRECT_DOMINANT_CAT:
        return _DIRECT_DOMINANT_CAT[dominant]
    if dominant == "BTS":
        alt_count = sum(1 for r in records if _has_alternance(r))
        return "vocational_alternance" if alt_count * 2 >= len(records) else "applied_sciences"
    if dominant == "Autre formation" and any(kw in joined for kw in _ART_FALLBACK_KEYWORDS):
        return "art_conservatory"
    return None


def _pick_category_code(records: list[dict[str, Any]], is_public: bool) -> str:
    fili_counts = Counter(_psup_str(r, "fili") for r in records)
    dominant = fili_counts.most_common(1)[0][0] if fili_counts else ""
    inst_name = " ".join(_psup_str(r, "g_ea_lib_vx").lower() for r in records[:3])
    joined = " ".join(
        f"{_psup_str(r, 'g_ea_lib_vx')} {_psup_str(r, 'lib_for_voe_ins')} {_psup_str(r, 'fil_lib_voe_acc')}".lower()
        for r in records[:10]
    )

    hit = _match_category_keywords(inst_name, _INST_KEYWORDS)
    if hit:
        return hit
    if _is_broad_university_group(dominant, inst_name, len(records)):
        return "public_university" if is_public else "private_university"
    joined_hit = _match_category_keywords(joined, _JOINED_KEYWORDS)
    if joined_hit:
        return joined_hit
    dominant_hit = _match_dominant_category(dominant, records, joined)
    if dominant_hit:
        return dominant_hit
    return "public_university" if is_public else "private_university"


def _estimate_min_grade(records: list[dict[str, Any]], access_rate: float) -> float:
    weighted_sum = 0.0
    total_weight = 0.0
    for r in records:
        p_no = _to_float(r.get("pct_sansmention")) or 0.0
        p_ab = _to_float(r.get("pct_ab")) or 0.0
        p_b = _to_float(r.get("pct_b")) or 0.0
        p_tb = _to_float(r.get("pct_tb")) or 0.0
        p_tbf = _to_float(r.get("pct_tbf")) or 0.0
        pct_sum = p_no + p_ab + p_b + p_tb + p_tbf
        if pct_sum <= 0:
            continue
        avg_bac = (11.0 * p_no + 13.0 * p_ab + 15.0 * p_b + 17.0 * p_tb + 18.5 * p_tbf) / pct_sum
        weight = float(_to_int(r.get("acc_tot")) or 1)
        weighted_sum += avg_bac * weight
        total_weight += weight

    if total_weight > 0:
        est = (weighted_sum / total_weight) - (access_rate / 100.0) * 2.5
        return round(max(10.0, min(18.5, est)), 1)
    fallback = 16.5 - (access_rate / 100.0) * 6.5
    return round(max(10.0, min(17.5, fallback)), 1)


def _estimate_tuition(contrat: str, cat_code: str, is_public: bool) -> float:
    if is_public:
        if cat_code == "engineering_school":
            return 601.0
        if cat_code in ("grande_ecole", "vocational_alternance"):
            return 0.0
        return 170.0
    if "sous contrat" in contrat.lower():
        return 2500.0
    return 7500.0


def _load_uni_lookups(
    conn: sqlite3.Connection,
) -> tuple[dict[str, int], dict[tuple[str, str], int], dict[str, int], dict[str, tuple[int, str]]]:
    cat_map = {
        r["code"]: int(r["id"])
        for r in conn.execute("SELECT id, code FROM university_categories").fetchall()
    }
    crit_defs = {
        r["code"]: (int(r["id"]), r["value_type"])
        for r in conn.execute("SELECT id, code, value_type FROM criteria_definitions").fetchall()
    }
    by_slug: dict[str, int] = {}
    fr_by_name_city: dict[tuple[str, str], int] = {}
    for u in conn.execute(
        "SELECT id, slug, country_code, city, name_en, name_fr FROM universities"
    ).fetchall():
        uid = int(u["id"])
        by_slug[u["slug"]] = uid
        if (u["country_code"] or "").upper() == "FR":
            norm_city = _norm_text(u["city"])
            for nm in (u["name_fr"], u["name_en"]):
                norm = _norm_text(nm)
                if norm:
                    fr_by_name_city[(norm, norm_city)] = uid
    return by_slug, fr_by_name_city, cat_map, crit_defs


def _upsert_institution_criteria(
    conn: sqlite3.Connection,
    uni_id: int,
    defs: dict[str, tuple[int, str]],
    values: dict[str, Any],
) -> None:
    rows = []
    for code, val in values.items():
        meta = defs.get(code)
        if not meta or val is None:
            continue
        cid, vtype = meta
        num_val = float(val) if vtype == "numeric" else None
        bool_val = int(bool(val)) if vtype == "boolean" else None
        txt_val = str(val) if vtype in ("enum", "text") else None
        rows.append((uni_id, cid, num_val, bool_val, txt_val))
    conn.executemany(
        """
        INSERT INTO university_criteria_values
            (university_id, criterion_id, num_value, bool_value, text_value)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(university_id, criterion_id) DO UPDATE SET
            num_value = excluded.num_value,
            bool_value = excluded.bool_value,
            text_value = excluded.text_value
        """,
        rows,
    )


_PARIS_DEPS = {"75", "92", "93", "94"}
_BIG_CITIES = {
    "paris", "lyon", "marseille", "toulouse", "lille", "bordeaux",
    "nice", "nantes", "strasbourg", "montpellier", "rennes",
}
_MID_CITIES = {
    "grenoble", "rouen", "nancy", "metz", "reims", "tours", "angers",
    "clermont ferrand", "dijon", "caen", "brest", "poitiers", "orleans",
    "aix en provence", "villeurbanne", "amiens", "besancon", "limoges",
}
_CAREER_DEFAULTS = {
    "engineering_school": (42000.0, 94.0, 9.0, 8.0, 75.0, "skill_portfolio_driven"),
    "business_school": (41000.0, 91.0, 9.0, 9.0, 65.0, "prestige_driven"),
    "grande_ecole": (45000.0, 93.0, 8.0, 9.0, 92.0, "prestige_driven"),
    "applied_sciences": (31000.0, 87.0, 8.0, 6.0, 68.0, "skill_portfolio_driven"),
    "medical_health": (38000.0, 96.0, 9.0, 7.0, 88.0, "balanced"),
    "vocational_alternance": (28000.0, 86.0, 9.0, 5.0, 42.0, "skill_portfolio_driven"),
    "art_conservatory": (29000.0, 78.0, 7.0, 7.0, 55.0, "skill_portfolio_driven"),
    "public_university": (33000.0, 84.0, 6.0, 7.0, 82.0, "research_academic"),
    "private_university": (35000.0, 86.0, 7.0, 7.0, 78.0, "balanced"),
}


def _classify_parcoursup_city(dep: str, city_norm: str) -> tuple[str, float, float, float, float]:
    if dep in _PARIS_DEPS or city_norm in _BIG_CITIES:
        living_mo = 1100.0 if (dep in _PARIS_DEPS or city_norm == "paris") else 820.0
        return "major_metropolis", living_mo, 9.0, 8.0, 8.0
    if city_norm in _MID_CITIES:
        return "mid_student_town", 700.0, 8.0, 7.0, 7.0
    return "rural_campus", 600.0, 5.0, 5.0, 5.0


def _derive_parcoursup_criteria(
    grp: list[dict[str, Any]],
    cat_code: str,
    is_public: bool,
    tuition: float,
    acceptance_rate: float,
) -> dict[str, Any]:
    """Derive A-H dynamic criteria values from an institution's Parcoursup records."""
    first = grp[0]
    city_norm = _norm_text(str(first.get("ville_etab") or first.get("dep_lib") or ""))
    dep = str(first.get("dep") or "").strip()
    selective_count = sum(1 for r in grp if "non sélective" not in (r.get("select_form") or "").lower())
    city_vibe, living_mo, transit, part_time, social = _classify_parcoursup_city(dep, city_norm)

    caps = [c for r in grp if (c := _to_int(r.get("capa_fin"))) is not None and c > 0]
    avg_class = round(sum(caps) / len(caps), 1) if caps else 45.0
    bours_vals = [b for r in grp if (b := _to_float(r.get("pct_bours"))) is not None]
    avg_bours = sum(bours_vals) / len(bours_vals) if bours_vals else 20.0

    salary, emp_rate, intern_s, alumni_s, further_pct, align = _CAREER_DEFAULTS.get(
        cat_code, (32000.0, 84.0, 7.0, 6.0, 70.0, "balanced")
    )
    stats = {
        "tuition": tuition,
        "acceptance_rate": acceptance_rate,
        "selective_count": selective_count,
        "city_vibe": city_vibe,
        "living_mo": living_mo,
        "transit": transit,
        "part_time": part_time,
        "social": social,
        "avg_class": avg_class,
        "avg_bours": avg_bours,
        "salary": salary,
        "emp_rate": emp_rate,
        "intern_s": intern_s,
        "alumni_s": alumni_s,
        "further_pct": further_pct,
        "align": align,
    }
    return _assemble_parcoursup_criteria_dict(grp, cat_code, is_public, stats)


def _faculty_ratio_score(avg_class: float) -> float:
    if avg_class <= 40:
        return 8.0
    return 7.0 if avg_class <= 90 else 5.0


def _campus_and_life_criteria(
    cat_code: str,
    is_public: bool,
    is_uni_like: bool,
    city_vibe: str,
    transit: float,
    social: float,
    avg_class: float,
) -> dict[str, Any]:
    return {
        "typical_class_size": min(500.0, avg_class),
        "faculty_student_ratio_score": _faculty_ratio_score(avg_class),
        "flexible_attendance_recorded": cat_code in ("public_university", "private_university"),
        "city_size_vibe": city_vibe,
        "transport_links_score": transit,
        "local_transit_quality_score": transit,
        "safety_walkability_score": 8.0 if city_vibe != "major_metropolis" else 7.0,
        "on_campus_housing_guaranteed": is_public and cat_code in ("public_university", "grande_ecole", "applied_sciences"),
        "off_campus_rental_ease": 4.0 if city_vibe == "major_metropolis" else 8.0,
        "catered_meal_plan_available": is_public,
        "housing_proximity_minutes": 15.0 if city_vibe != "major_metropolis" else 30.0,
        "essentials_proximity_score": 9.0 if city_vibe != "rural_campus" else 6.0,
        "campus_layout_type": "city_center_scattered" if city_vibe == "major_metropolis" else "self_contained_green",
        "department_facilities_score": 8.0 if cat_code in ("engineering_school", "medical_health", "applied_sciences") else 7.0,
        "library_study_24_7": cat_code in ("public_university", "medical_health", "grande_ecole"),
        "campus_it_wifi_score": 8.0 if is_uni_like else 7.0,
        "sports_facilities_score": 8.0 if is_uni_like else 6.0,
        "student_clubs_score": 8.0 if is_uni_like else 5.0,
        "social_scene_intensity": social,
        "health_mental_services_score": 8.0 if is_public else 6.0,
        "disability_neurodiversity_support": True,
        "student_satisfaction_score": 8.0 if cat_code in ("engineering_school", "applied_sciences", "grande_ecole") else 7.0,
    }


def _assemble_parcoursup_criteria_dict(
    grp: list[dict[str, Any]],
    cat_code: str,
    is_public: bool,
    stats: dict[str, Any],
) -> dict[str, Any]:
    hands_on = cat_code in ("engineering_school", "applied_sciences", "vocational_alternance", "art_conservatory")
    is_uni_like = cat_code in ("public_university", "private_university", "engineering_school", "business_school", "grande_ecole", "medical_health")
    tuition = stats["tuition"]
    living_mo = stats["living_mo"]

    return {
        "tuition_annual_eur": tuition,
        "total_annual_budget_eur": round(tuition + living_mo * 10.0, 0),
        "local_cost_of_living_eur": living_mo,
        "parents_income_aid_threshold_eur": 38000.0 if is_public else 25000.0,
        "merit_scholarships_available": is_public or stats["avg_bours"] >= 15.0,
        "emergency_hardship_funds": is_public,
        "part_time_work_availability": stats["part_time"],
        "alternance_available": any(_has_alternance(rec) for rec in grp),
        "wanted_salary_start_eur": stats["salary"],
        "graduate_employment_rate_pct": stats["emp_rate"],
        "mandatory_internships_score": stats["intern_s"],
        "alumni_network_score": stats["alumni_s"],
        "on_campus_recruiting_score": 8.0 if cat_code in ("engineering_school", "business_school", "grande_ecole") else 6.0,
        "entrepreneurship_support_score": 8.0 if cat_code in ("engineering_school", "business_school") else 5.0,
        "further_study_pathway_pct": stats["further_pct"],
        "industry_alignment_type": stats["align"],
        "curriculum_elective_flexibility": 8.0 if cat_code in ("public_university", "private_university") else 6.0,
        "teaching_style": "hands_on_project" if hands_on else "theoretical_lecture",
        "assessment_method": "continuous_projects" if hands_on else "mixed",
        "interdisciplinary_flexibility": cat_code in ("public_university", "private_university", "grande_ecole"),
        "instruction_language": "bilingual" if cat_code in ("business_school", "grande_ecole") else "local_only",
        "official_accreditation": True,
        "undergrad_research_opportunities": cat_code in ("public_university", "medical_health", "engineering_school", "grande_ecole"),
        "erasmus_bilateral_partners_count": 180.0 if is_uni_like else 20.0,
        "double_degree_international": cat_code in ("engineering_school", "business_school", "grande_ecole", "public_university"),
        "mandatory_study_abroad": cat_code == "business_school",
        "international_student_ratio_pct": 18.0 if is_uni_like else 6.0,
        "language_learning_support": is_uni_like,
        "acceptance_rate_pct": stats["acceptance_rate"],
        "entry_requirement_type": "grades_only" if stats["selective_count"] * 2 >= len(grp) else "open_admission",
        **_campus_and_life_criteria(
            cat_code, is_public, is_uni_like, stats["city_vibe"],
            stats["transit"], stats["social"], stats["avg_class"],
        ),
    }


def _record_dataset_sync(
    conn: sqlite3.Connection,
    dataset_id: str,
    title: str,
    records_count: int,
    synced_count: int,
) -> None:
    conn.execute(
        """
        INSERT INTO parcoursup_datasets (dataset_id, title, records_count, synced_count, synced_at)
        VALUES (?, ?, ?, ?, datetime('now'))
        ON CONFLICT(dataset_id) DO UPDATE SET
            title = CASE WHEN excluded.title != '' THEN excluded.title ELSE parcoursup_datasets.title END,
            records_count = CASE WHEN excluded.records_count > 0 THEN excluded.records_count ELSE parcoursup_datasets.records_count END,
            synced_count = excluded.synced_count,
            synced_at = datetime('now')
        """,
        (dataset_id, title, records_count, synced_count),
    )


def _compute_parcoursup_uni_metadata(
    uai: str,
    grp: list[dict[str, Any]],
    cat_map: dict[str, int],
) -> dict[str, Any]:
    first = grp[0]
    inst_name = _psup_str(first, "g_ea_lib_vx") or uai
    city = _psup_str(first, "ville_etab", "dep_lib") or "France"
    contrat = _psup_str(first, "contrat_etab")
    is_public = int(contrat.lower() == "public" or contrat == "")
    cat_code = _pick_category_code(grp, bool(is_public))
    cat_id = cat_map.get(cat_code) or cat_map.get("public_university") or next(iter(cat_map.values()))

    rates = [r_val for rec in grp if (r_val := _to_float(rec.get("taux_acces_ens"))) is not None]
    # Without a published access rate there is no admission data: 50.0 is only a column
    # filler and the row is flagged so the search engine never reports it as a probability.
    acceptance_rate = round(sum(rates) / len(rates), 1) if rates else 50.0
    geos = [g for rec in grp if (g := _parse_geo(rec.get("g_olocalisation_des_formations"))) and g[0] is not None]
    tracks = [f for f, _ in Counter(_psup_str(rec, "fili") for rec in grp if rec.get("fili")).most_common(3)]
    seats = sum(_to_int(rec.get("capa_fin")) or 0 for rec in grp)
    sess = _psup_str(first, "session")
    dep_code = _psup_str(first, "dep")
    return {
        "uai": uai,
        "inst_name": inst_name,
        "city": city,
        "region": _psup_str(first, "region_etab_aff"),
        "is_public": is_public,
        "cat_code": cat_code,
        "cat_id": cat_id,
        "has_rates": bool(rates),
        "acceptance_rate": acceptance_rate,
        "min_grade": _estimate_min_grade(grp, acceptance_rate),
        "g_lat": round(sum(g[0] for g in geos) / len(geos), 5) if geos else None,
        "g_lon": round(sum(g[1] for g in geos) / len(geos), 5) if geos else None,
        "tuition": _estimate_tuition(contrat, cat_code, bool(is_public)),
        "website": next((_psup_str(rec, "lien_form_psup") for rec in grp if rec.get("lien_form_psup")), ""),
        "summary_en": f"{_PSUP_LABEL} {sess} · {len(grp)} program(s) ({', '.join(tracks)}) · {seats} seats · {city} ({dep_code}).",
        "summary_fr": f"{_PSUP_LABEL} {sess} · {len(grp)} formation(s) ({', '.join(tracks)}) · {seats} places · {city} ({dep_code}).",
    }


def _update_parcoursup_uni_row(conn: sqlite3.Connection, uni_id: int, meta: dict[str, Any]) -> None:
    has_rates = int(meta["has_rates"])
    conn.execute(
        """
        UPDATE universities
        SET category_id = CASE WHEN slug LIKE 'psup-%' THEN ? ELSE category_id END,
            is_public = CASE WHEN slug LIKE 'psup-%' OR sector_known = 0 THEN ? ELSE is_public END,
            sector_known = 1,
            acceptance_rate = CASE WHEN ? THEN ? ELSE acceptance_rate END,
            min_grade = CASE WHEN ? THEN ? ELSE min_grade END,
            has_admission_data = CASE WHEN ? THEN 1 ELSE has_admission_data END,
            lat = COALESCE(lat, ?),
            lon = COALESCE(lon, ?),
            website = CASE WHEN website = '' THEN ? ELSE website END,
            summary_en = CASE WHEN slug LIKE 'psup-%' OR summary_en = '' THEN ? ELSE summary_en END,
            summary_fr = CASE WHEN slug LIKE 'psup-%' OR summary_fr = '' THEN ? ELSE summary_fr END
        WHERE id = ?
        """,
        (
            meta["cat_id"], meta["is_public"], has_rates, meta["acceptance_rate"], has_rates, meta["min_grade"],
            has_rates, meta["g_lat"], meta["g_lon"], meta["website"], meta["summary_en"], meta["summary_fr"], uni_id,
        ),
    )


def _insert_parcoursup_uni_row(conn: sqlite3.Connection, slug: str, meta: dict[str, Any]) -> int:
    inst_name, city, reg = meta["inst_name"], meta["city"], meta["region"]
    cur = conn.execute(
        """
        INSERT INTO universities
            (slug, name_en, name_fr, country_code, city, category_id,
             is_public, acceptance_rate, min_grade, tuition_annual_eur,
             website, summary_en, summary_fr, region, lat, lon, source, external_id,
             has_admission_data, tuition_is_estimate, sector_known, city_norm, search_text)
        VALUES (?, ?, ?, 'FR', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'parcoursup', ?, ?, 1, 1, ?, ?)
        """,
        (
            slug, inst_name, inst_name, city, meta["cat_id"], meta["is_public"],
            meta["acceptance_rate"], meta["min_grade"], meta["tuition"], meta["website"],
            meta["summary_en"], meta["summary_fr"], reg, meta["g_lat"], meta["g_lon"],
            meta["uai"], int(meta["has_rates"]), fold(city), search_text_for(inst_name, city, reg),
        ),
    )
    return int(cur.lastrowid)


def _upsert_parcoursup_university(
    conn: sqlite3.Connection,
    uai: str,
    grp: list[dict[str, Any]],
    existing_by_slug: dict[str, int],
    existing_fr_by_name_city: dict[tuple[str, str], int],
    cat_map: dict[str, int],
    crit_defs: dict[str, tuple[int, str]],
    register_index: _ExistingIndex,
    update_universities: bool,
) -> int:
    meta = _compute_parcoursup_uni_metadata(uai, grp, cat_map)
    slug = f"psup-{uai.lower()}"
    name_city_key = (_norm_text(meta["inst_name"]), _norm_text(meta["city"]))
    uni_id = existing_by_slug.get(slug) or existing_fr_by_name_city.get(name_city_key)
    if uni_id is None:
        uni_id = register_index.find(
            {
                "id": f"PSUP-{uai}", "country": "FR", "name": meta["inst_name"],
                "name_en": meta["inst_name"], "name_fr": meta["inst_name"], "city": meta["city"],
                "lat": meta["g_lat"], "lon": meta["g_lon"], "acronyms": [], "_foreign": True,
            }
        )

    if uni_id is not None and update_universities:
        _update_parcoursup_uni_row(conn, uni_id, meta)
    elif uni_id is None:
        uni_id = _insert_parcoursup_uni_row(conn, slug, meta)
        existing_by_slug[slug] = uni_id
        existing_fr_by_name_city[name_city_key] = uni_id

    if update_universities:
        _upsert_institution_criteria(
            conn,
            uni_id,
            crit_defs,
            _derive_parcoursup_criteria(grp, meta["cat_code"], bool(meta["is_public"]), meta["tuition"], meta["acceptance_rate"]),
        )
    return uni_id


def _build_formation_tuple(idx: int, rec: dict[str, Any], uai_to_uni_id: dict[str, int]) -> Optional[tuple[str, tuple[Any, ...]]]:
    uai = _psup_str(rec, "cod_uai")
    if not uai:
        return None
    sess = _psup_str(rec, "session")
    contrat = _psup_str(rec, "contrat_etab")
    select_form = _psup_str(rec, "select_form")
    lat, lon = _parse_geo(rec.get("g_olocalisation_des_formations"))
    return sess, (
        _formation_code(rec, idx), uai, sess, uai_to_uni_id.get(uai), _psup_str(rec, "g_ea_lib_vx"),
        contrat, int(contrat.lower() == "public"), _psup_str(rec, "fili"),
        select_form, int("non sélective" not in select_form.lower()),
        _psup_str(rec, "lib_for_voe_ins", "fil_lib_voe_acc", "form_lib_voe_acc", "fili"),
        _psup_str(rec, "lib_comp_voe_ins"), _psup_str(rec, "form_lib_voe_acc"),
        _psup_str(rec, "detail_forma"), _psup_str(rec, "ville_etab", "dep_lib"), _psup_str(rec, "dep"),
        _psup_str(rec, "dep_lib"), _psup_str(rec, "region_etab_aff"), _psup_str(rec, "acad_mies"),
        lat, lon,
        _to_int(rec.get("capa_fin")), _to_int(rec.get("voe_tot")), _to_int(rec.get("prop_tot")),
        _to_int(rec.get("acc_tot")), _to_float(rec.get("taux_acces_ens")), _to_float(rec.get("pct_f")),
        _to_float(rec.get("pct_bours")), _to_float(rec.get("pct_neobac")), _to_float(rec.get("pct_sansmention")),
        _to_float(rec.get("pct_ab")), _to_float(rec.get("pct_b")), _to_float(rec.get("pct_tb")),
        _to_float(rec.get("pct_tbf")), _to_float(rec.get("part_acces_gen")), _to_float(rec.get("part_acces_tec")),
        _to_float(rec.get("part_acces_pro")), _psup_str(rec, "lien_form_psup"),
        _psup_str(rec, "etablissement_id_paysage"), json.dumps(rec, ensure_ascii=False),
    )


def sync_parcoursup_to_db(
    conn: sqlite3.Connection,
    *,
    records: list[dict[str, Any]] | None = None,
    dataset_id: str = PARCOURSUP_DATASET,
    update_universities: bool = True,
    lang: str = "fr",
    api_key: str | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    """Download a Parcoursup formations dataset (all raw fields) and upsert into SQLite."""
    rows = records if records is not None else download_all_parcoursup_records(
        dataset_id=dataset_id, lang=lang, api_key=api_key, timeout=timeout
    )
    if not rows:
        return {"formations_synced": 0, "universities_synced": 0, "session": ""}

    existing_by_slug, existing_fr_by_name_city, cat_map, crit_defs = _load_uni_lookups(conn)
    register_index = _ExistingIndex(conn)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for rec in rows:
        uai = str(rec.get("cod_uai") or "").strip()
        if uai:
            grouped.setdefault(uai, []).append(rec)

    uai_to_uni_id = {
        uai: _upsert_parcoursup_university(
            conn, uai, grp, existing_by_slug, existing_fr_by_name_city,
            cat_map, crit_defs, register_index, update_universities,
        )
        for uai, grp in grouped.items()
    }

    formation_tuples = []
    sessions: set[str] = set()
    for idx, rec in enumerate(rows):
        built = _build_formation_tuple(idx, rec, uai_to_uni_id)
        if built is None:
            continue
        sess, tup = built
        if sess:
            sessions.add(sess)
        formation_tuples.append(tup)

    conn.executemany(
        """
        INSERT INTO parcoursup_formations (
            cod_aff_form, cod_uai, session, university_id, institution_name,
            contrat_etab, is_public, fili, select_form, is_selective,
            program_name, full_label, form_label, detail_label,
            city, department_code, department_name, region, academy,
            lat, lon, capacity, applicants_total, offers_total, accepted_total,
            access_rate, pct_women, pct_scholarship, pct_neobac,
            pct_no_mention, pct_mention_ab, pct_mention_b, pct_mention_tb, pct_mention_tbf,
            part_acces_gen, part_acces_tec, part_acces_pro,
            parcoursup_url, paysage_id, raw_json, synced_at
        )
        VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now')
        )
        ON CONFLICT(cod_aff_form, session) DO UPDATE SET
            cod_uai = excluded.cod_uai,
            university_id = excluded.university_id,
            institution_name = excluded.institution_name,
            contrat_etab = excluded.contrat_etab,
            is_public = excluded.is_public,
            fili = excluded.fili,
            select_form = excluded.select_form,
            is_selective = excluded.is_selective,
            program_name = excluded.program_name,
            full_label = excluded.full_label,
            form_label = excluded.form_label,
            detail_label = excluded.detail_label,
            city = excluded.city,
            department_code = excluded.department_code,
            department_name = excluded.department_name,
            region = excluded.region,
            academy = excluded.academy,
            lat = excluded.lat,
            lon = excluded.lon,
            capacity = excluded.capacity,
            applicants_total = excluded.applicants_total,
            offers_total = excluded.offers_total,
            accepted_total = excluded.accepted_total,
            access_rate = excluded.access_rate,
            pct_women = excluded.pct_women,
            pct_scholarship = excluded.pct_scholarship,
            pct_neobac = excluded.pct_neobac,
            pct_no_mention = excluded.pct_no_mention,
            pct_mention_ab = excluded.pct_mention_ab,
            pct_mention_b = excluded.pct_mention_b,
            pct_mention_tb = excluded.pct_mention_tb,
            pct_mention_tbf = excluded.pct_mention_tbf,
            part_acces_gen = excluded.part_acces_gen,
            part_acces_tec = excluded.part_acces_tec,
            part_acces_pro = excluded.part_acces_pro,
            parcoursup_url = excluded.parcoursup_url,
            paysage_id = excluded.paysage_id,
            raw_json = excluded.raw_json,
            synced_at = datetime('now')
        """,
        formation_tuples,
    )
    _record_dataset_sync(conn, dataset_id, "", len(rows), len(formation_tuples))
    _finish_parcoursup_universities(conn)
    conn.commit()
    return {
        "formations_synced": len(formation_tuples),
        "universities_synced": len(uai_to_uni_id),
        "session": max(sessions) if sessions else "",
    }


def _finish_parcoursup_universities(conn: sqlite3.Connection) -> None:
    """Give institutions linked to Parcoursup data coordinates and search columns.

    Coordinates come from the average of their formations / cartography records; towns
    are geocoded through the gazetteer as a last resort. Never overwrites a known position.
    """
    for table in ("parcoursup_formations", "parcoursup_cartography"):
        conn.execute(
            f"""
            UPDATE universities
            SET lat = (SELECT AVG(f.lat) FROM {table} f WHERE f.university_id = universities.id AND f.lat IS NOT NULL AND f.lon IS NOT NULL),
                lon = (SELECT AVG(f.lon) FROM {table} f WHERE f.university_id = universities.id AND f.lat IS NOT NULL AND f.lon IS NOT NULL)
            WHERE (lat IS NULL OR lon IS NULL)
              AND EXISTS (SELECT 1 FROM {table} f WHERE f.university_id = universities.id AND f.lat IS NOT NULL AND f.lon IS NOT NULL)
            """
        )
    refresh_search_columns(conn)
    geocode_missing_coordinates(conn)


def _ensure_institution_for_uai(
    conn: sqlite3.Connection,
    uai: str,
    name: str,
    city: str,
    is_public: int,
    cat_code: str,
    website: str,
    summary_fr: str,
    existing_by_slug: dict[str, int],
    existing_fr_by_name_city: dict[tuple[str, str], int],
    cat_map: dict[str, int],
) -> int:
    slug = f"psup-{uai.lower()}"
    key = (_norm_text(name), _norm_text(city))
    uni_id = existing_by_slug.get(slug) or existing_fr_by_name_city.get(key)
    if uni_id is not None:
        return uni_id

    cat_id = cat_map.get(cat_code) or cat_map.get("public_university") or next(iter(cat_map.values()))
    cur = conn.execute(
        """
        INSERT INTO universities
            (slug, name_en, name_fr, country_code, city, category_id,
             is_public, acceptance_rate, min_grade, tuition_annual_eur,
             website, summary_en, summary_fr, source, external_id,
             has_admission_data, tuition_is_estimate, sector_known, city_norm, search_text)
        VALUES (?, ?, ?, 'FR', ?, ?, ?, 50.0, 11.0, ?, ?, ?, ?, 'parcoursup', ?, 0, 1, 1, ?, ?)
        """,
        (
            slug,
            name or uai,
            name or uai,
            city or "France",
            cat_id,
            is_public,
            170.0 if is_public else 5000.0,
            website,
            summary_fr,
            summary_fr,
            uai,
            fold(city or "France"),
            search_text_for(name or uai, city),
        ),
    )
    uni_id = int(cur.lastrowid)
    existing_by_slug[slug] = uni_id
    existing_fr_by_name_city[key] = uni_id
    return uni_id


def _record_carto_uai_enrichment(
    uai_enrich: dict[int, dict[str, Any]],
    uni_id: int,
    etab_url: str,
    flags: tuple[int, int, int],
) -> None:
    has_int, has_app, has_amg = flags
    info = uai_enrich.setdefault(uni_id, {"url": "", "internat": False, "app": False, "amg": False})
    if not info["url"] and etab_url:
        info["url"] = etab_url
    info["internat"] = info["internat"] or bool(has_int)
    info["app"] = info["app"] or bool(has_app)
    info["amg"] = info["amg"] or bool(has_amg)


def _build_carto_tuple(
    conn: sqlite3.Connection,
    idx: int,
    rec: dict[str, Any],
    annee: str | None,
    latest_year: str,
    lookups: tuple[dict[str, int], dict[tuple[str, str], int], dict[str, int]],
    uai_enrich: dict[int, dict[str, Any]],
) -> Optional[tuple[Any, ...]]:
    gta = _psup_str(rec, "gta", "code_formation") or f"row-{idx}"
    yr = _psup_str(rec, "annee") or (annee or "").strip()
    if not gta or not yr:
        return None
    by_slug, fr_by_name_city, cat_map = lookups
    uai = _psup_str(rec, "etab_uai")
    name = _psup_str(rec, "etab_nom") or uai
    commune = _psup_str(rec, "commune", "departement") or "France"
    is_public = int("public" in _psup_str(rec, "tc").lower())
    etab_url = _psup_str(rec, "etab_url")
    fiche_url = _psup_str(rec, "fiche")
    flags = (int(bool(rec.get("int"))), int(bool(rec.get("app"))), int(bool(rec.get("amg"))))
    lat, lon = _parse_geo(rec.get("etab_gps"))

    uni_id = None
    if uai:
        base_cat = "public_university" if is_public else "private_university"
        cat = "vocational_alternance" if flags[1] else base_cat
        uni_id = _ensure_institution_for_uai(
            conn, uai, name, commune, is_public, cat, etab_url or fiche_url,
            f"{_PSUP_LABEL} {yr} · {commune}", by_slug, fr_by_name_city, cat_map,
        )
        if yr == latest_year:
            _record_carto_uai_enrichment(uai_enrich, uni_id, etab_url, flags)

    return (
        gta, yr, uai, name, uni_id, commune,
        _psup_str(rec, "departement"), _psup_str(rec, "region"),
        etab_url, fiche_url, flags[0], flags[1], flags[2], lat, lon,
        json.dumps(rec, ensure_ascii=False),
    )


def _apply_carto_enrichment(
    conn: sqlite3.Connection,
    uai_enrich: dict[int, dict[str, Any]],
    crit_defs: dict[str, tuple[int, str]],
) -> None:
    for uni_id, info in uai_enrich.items():
        if info["url"]:
            conn.execute(
                """
                UPDATE universities
                SET website = CASE
                    WHEN website = '' OR website LIKE 'https://dossier.parcoursup.fr%' THEN ?
                    ELSE website
                END
                WHERE id = ?
                """,
                (info["url"], uni_id),
            )
        _upsert_institution_criteria(
            conn,
            uni_id,
            crit_defs,
            {
                "on_campus_housing_guaranteed": info["internat"],
                "disability_neurodiversity_support": info["amg"],
                "alternance_available": info["app"] or None,
            },
        )


def sync_cartography_to_db(
    conn: sqlite3.Connection,
    *,
    records: list[dict[str, Any]] | None = None,
    annee: str | None = None,
    lang: str = "fr",
    api_key: str | None = None,
    timeout: int = 240,
) -> int:
    """Download fr-esr-cartographie_formations_parcoursup (all years by default) and store in SQLite."""
    if annee is not None and not _YEAR_RE.fullmatch(annee):
        raise ValueError("Invalid cartography year")
    where_filter = f"annee='{annee}'" if annee else None
    rows = records if records is not None else download_all_parcoursup_records(
        dataset_id=PARCOURSUP_CARTO_DATASET,
        lang=lang,
        where=where_filter,
        api_key=api_key,
        timeout=timeout,
    )
    if not rows:
        return 0

    by_slug, fr_by_name_city, cat_map, crit_defs = _load_uni_lookups(conn)
    latest_year = max((str(r.get("annee") or "") for r in rows), default="")
    uai_enrich: dict[int, dict[str, Any]] = {}
    lookups = (by_slug, fr_by_name_city, cat_map)
    tuples = [
        t for idx, rec in enumerate(rows)
        if (t := _build_carto_tuple(conn, idx, rec, annee, latest_year, lookups, uai_enrich)) is not None
    ]
    _apply_carto_enrichment(conn, uai_enrich, crit_defs)

    conn.executemany(
        """
        INSERT INTO parcoursup_cartography (
            gta, annee, etab_uai, etab_nom, university_id, commune, departement,
            region, etab_url, fiche_url, has_internat, has_apprentissage,
            has_amg, lat, lon, raw_json, synced_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(gta, annee) DO UPDATE SET
            etab_uai = excluded.etab_uai,
            etab_nom = excluded.etab_nom,
            university_id = excluded.university_id,
            commune = excluded.commune,
            departement = excluded.departement,
            region = excluded.region,
            etab_url = excluded.etab_url,
            fiche_url = excluded.fiche_url,
            has_internat = excluded.has_internat,
            has_apprentissage = excluded.has_apprentissage,
            has_amg = excluded.has_amg,
            lat = excluded.lat,
            lon = excluded.lon,
            raw_json = excluded.raw_json,
            synced_at = datetime('now')
        """,
        tuples,
    )
    _record_dataset_sync(conn, PARCOURSUP_CARTO_DATASET, "", len(rows), len(tuples))
    _finish_parcoursup_universities(conn)
    conn.commit()
    return len(tuples)


def _build_apprenticeship_tuple(
    conn: sqlite3.Connection,
    rec: dict[str, Any],
    lookups: tuple[dict[str, int], dict[tuple[str, str], int], dict[str, int]],
    alt_unis: set[int],
) -> Optional[tuple[Any, ...]]:
    aff = str(rec.get("cod_aff_form") or "").strip()
    sess = str(rec.get("session") or "").strip()
    if not aff or not sess:
        return None
    by_slug, fr_by_name_city, cat_map = lookups
    uai = str(rec.get("cod_uai") or "").strip()
    inst_name = str(rec.get("g_ea_lib_vx") or uai).strip()
    city = str(rec.get("ville_etab") or rec.get("dep_lib") or "France").strip()
    is_public = 1 if str(rec.get("contrat_etab") or "").lower() == "public" else 0
    url = str(rec.get("lien_form_psup") or "").strip()
    lat, lon = _parse_geo(rec.get("g_olocalisation_des_formations"))

    uni_id = None
    if uai:
        uni_id = _ensure_institution_for_uai(
            conn, uai, inst_name, city, is_public, "vocational_alternance", url,
            f"{_PSUP_LABEL} Apprentissage {sess} · {city}", by_slug, fr_by_name_city, cat_map,
        )
        alt_unis.add(uni_id)

    return (
        aff, sess, uai, uni_id, inst_name,
        str(rec.get("lib_for_voe_ins") or "").strip(), str(rec.get("fili") or "").strip(),
        city, str(rec.get("dep_lib") or "").strip(), str(rec.get("region_etab_aff") or "").strip(),
        _to_int(rec.get("capa_fin")), _to_int(rec.get("voe_tot")), _to_int(rec.get("prop_tot")),
        lat, lon, url, json.dumps(rec, ensure_ascii=False),
    )


def sync_apprenticeships_to_db(
    conn: sqlite3.Connection,
    *,
    records: list[dict[str, Any]] | None = None,
    lang: str = "fr",
    api_key: str | None = None,
    timeout: int = 180,
) -> int:
    """Download fr-esr-parcoursup-apprentissage and store all records in SQLite."""
    rows = records if records is not None else download_all_parcoursup_records(
        dataset_id=PARCOURSUP_APPRENTICE_DATASET,
        lang=lang,
        api_key=api_key,
        timeout=timeout,
    )
    if not rows:
        return 0

    by_slug, fr_by_name_city, cat_map, crit_defs = _load_uni_lookups(conn)
    alt_unis: set[int] = set()
    lookups = (by_slug, fr_by_name_city, cat_map)
    tuples = [t for rec in rows if (t := _build_apprenticeship_tuple(conn, rec, lookups, alt_unis)) is not None]

    for uni_id in alt_unis:
        _upsert_institution_criteria(conn, uni_id, crit_defs, {"alternance_available": True})

    conn.executemany(
        """
        INSERT INTO parcoursup_apprenticeships (
            cod_aff_form, session, cod_uai, university_id, institution_name,
            program_name, fili, city, department_name, region,
            capacity, applicants_total, offers_total, lat, lon,
            parcoursup_url, raw_json, synced_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(cod_aff_form, session) DO UPDATE SET
            cod_uai = excluded.cod_uai,
            university_id = excluded.university_id,
            institution_name = excluded.institution_name,
            program_name = excluded.program_name,
            fili = excluded.fili,
            city = excluded.city,
            department_name = excluded.department_name,
            region = excluded.region,
            capacity = excluded.capacity,
            applicants_total = excluded.applicants_total,
            offers_total = excluded.offers_total,
            lat = excluded.lat,
            lon = excluded.lon,
            parcoursup_url = excluded.parcoursup_url,
            raw_json = excluded.raw_json,
            synced_at = datetime('now')
        """,
        tuples,
    )
    _record_dataset_sync(conn, PARCOURSUP_APPRENTICE_DATASET, "", len(rows), len(tuples))
    conn.commit()
    return len(tuples)


def sync_specialties_to_db(
    conn: sqlite3.Connection,
    *,
    records: list[dict[str, Any]] | None = None,
    dataset_id: str = PARCOURSUP_SPECIALTY_DATASET,
    default_year: str = "legacy",
    lang: str = "fr",
    api_key: str | None = None,
    timeout: int = 180,
) -> int:
    """Download high-school specialty (doublette) admission statistics into SQLite."""
    rows = records if records is not None else download_all_parcoursup_records(
        dataset_id=dataset_id,
        lang=lang,
        api_key=api_key,
        timeout=timeout,
    )
    if not rows:
        return 0

    tuples = []
    for rec in rows:
        yr = str(rec.get("annee_du_bac") or default_year).strip()
        raw_dbl = rec.get("doublette")
        doublette = " + ".join(str(x).strip() for x in raw_dbl) if isinstance(raw_dbl, list) else str(raw_dbl or "").strip()
        formation = str(rec.get("formation") or "").strip()
        lib = str(rec.get("libelle_complet") or formation).strip()
        if not yr or not doublette or not lib:
            continue
        tuples.append(
            (
                yr,
                doublette,
                str(rec.get("regroupement_de_formations") or "").strip(),
                formation,
                lib,
                _to_int(rec.get("voeux")),
                _to_int(rec.get("propositions_d_admissions")),
                _to_int(rec.get("acceptations")),
                json.dumps(rec, ensure_ascii=False),
            )
        )

    conn.executemany(
        """
        INSERT INTO parcoursup_specialties (
            annee_du_bac, doublette, regroupement, formation, libelle_complet,
            voeux, propositions, acceptations, raw_json, synced_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        ON CONFLICT(annee_du_bac, doublette, libelle_complet) DO UPDATE SET
            regroupement = excluded.regroupement,
            formation = excluded.formation,
            voeux = excluded.voeux,
            propositions = excluded.propositions,
            acceptations = excluded.acceptations,
            raw_json = excluded.raw_json,
            synced_at = datetime('now')
        """,
        tuples,
    )
    _record_dataset_sync(conn, dataset_id, "", len(rows), len(tuples))
    conn.commit()
    return len(tuples)


def sync_all_parcoursup_datasets(
    conn: sqlite3.Connection,
    *,
    lang: str = "fr",
    api_key: str | None = None,
    timeout: int = 240,
) -> dict[str, Any]:
    """Discover and download ALL Parcoursup datasets from the API catalog into SQLite."""
    try:
        catalog = fetch_parcoursup_catalog(api_key=api_key, timeout=15)
    except requests.RequestException:
        catalog = []

    meta_by_id = {item["dataset_id"]: item for item in catalog}
    all_ids = list(meta_by_id.keys()) if meta_by_id else (
        KNOWN_FORMATION_DATASETS + [PARCOURSUP_CARTO_DATASET, PARCOURSUP_APPRENTICE_DATASET] + KNOWN_SPECIALTY_DATASETS
    )

    formation_ids = [PARCOURSUP_DATASET] + [
        d for d in sorted(all_ids, reverse=True)
        if d != PARCOURSUP_DATASET
        and d.startswith("fr-esr-parcoursup")
        and "apprentissage" not in d
        and "specialite" not in d
        and "cartographie" not in d
    ]
    specialty_ids = [d for d in sorted(all_ids, reverse=True) if "specialite" in d]

    formations_total = 0
    latest_summary: dict[str, Any] = {}
    for did in formation_ids:
        is_primary = did == PARCOURSUP_DATASET
        res = sync_parcoursup_to_db(
            conn,
            dataset_id=did,
            update_universities=is_primary,
            lang=lang,
            api_key=api_key,
            timeout=timeout,
        )
        if is_primary:
            latest_summary = res
        formations_total += res["formations_synced"]
        if did in meta_by_id:
            _record_dataset_sync(conn, did, meta_by_id[did]["title"], meta_by_id[did]["records_count"], res["formations_synced"])

    carto_count = sync_cartography_to_db(conn, annee=None, lang=lang, api_key=api_key, timeout=timeout)
    if PARCOURSUP_CARTO_DATASET in meta_by_id:
        _record_dataset_sync(conn, PARCOURSUP_CARTO_DATASET, meta_by_id[PARCOURSUP_CARTO_DATASET]["title"], meta_by_id[PARCOURSUP_CARTO_DATASET]["records_count"], carto_count)

    app_count = sync_apprenticeships_to_db(conn, lang=lang, api_key=api_key, timeout=timeout)
    if PARCOURSUP_APPRENTICE_DATASET in meta_by_id:
        _record_dataset_sync(conn, PARCOURSUP_APPRENTICE_DATASET, meta_by_id[PARCOURSUP_APPRENTICE_DATASET]["title"], meta_by_id[PARCOURSUP_APPRENTICE_DATASET]["records_count"], app_count)

    spec_total = 0
    for did in specialty_ids:
        cnt = sync_specialties_to_db(conn, dataset_id=did, lang=lang, api_key=api_key, timeout=timeout)
        spec_total += cnt
        if did in meta_by_id:
            _record_dataset_sync(conn, did, meta_by_id[did]["title"], meta_by_id[did]["records_count"], cnt)

    conn.commit()
    total_unis = conn.execute("SELECT COUNT(*) FROM universities").fetchone()[0]
    return {
        **latest_summary,
        "datasets_synced": len(formation_ids) + len(specialty_ids) + 2,
        "formations_synced": formations_total,
        "cartography_synced": carto_count,
        "apprenticeships_synced": app_count,
        "specialties_synced": spec_total,
        "total_records_synced": formations_total + carto_count + app_count + spec_total,
        "total_universities_in_db": int(total_unis),
    }


def get_parcoursup_sync_status(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return local Parcoursup DB sync counts across all stored tables and datasets."""
    row = conn.execute(
        """
        SELECT COUNT(*) AS formations_count,
               COUNT(DISTINCT cod_uai) AS institutions_count,
               MAX(synced_at) AS last_synced_at
        FROM parcoursup_formations
        """
    ).fetchone()
    carto_count = conn.execute("SELECT COUNT(*) FROM parcoursup_cartography").fetchone()[0]
    app_count = conn.execute("SELECT COUNT(*) FROM parcoursup_apprenticeships").fetchone()[0]
    spec_count = conn.execute("SELECT COUNT(*) FROM parcoursup_specialties").fetchone()[0]
    sess_rows = conn.execute(
        "SELECT DISTINCT session FROM parcoursup_formations WHERE session != '' ORDER BY session DESC"
    ).fetchall()
    ds_rows = conn.execute(
        "SELECT dataset_id, title, records_count, synced_count, synced_at FROM parcoursup_datasets ORDER BY dataset_id"
    ).fetchall()
    formations_count = int(row["formations_count"]) if row else 0
    return {
        "synced": formations_count > 0 or carto_count > 0 or app_count > 0 or spec_count > 0,
        "formations_count": formations_count,
        "cartography_count": int(carto_count),
        "apprenticeships_count": int(app_count),
        "specialties_count": int(spec_count),
        "total_records": formations_count + int(carto_count) + int(app_count) + int(spec_count),
        "institutions_count": int(row["institutions_count"]) if row else 0,
        "last_synced_at": row["last_synced_at"] if row else None,
        "sessions": [r["session"] for r in sess_rows],
        "datasets": [dict(d) for d in ds_rows],
    }


def format_parcoursup_row(r: sqlite3.Row) -> dict[str, Any]:
    """Format a parcoursup_formations row with all raw API fields + normalized keys."""
    payload: dict[str, Any] = {}
    raw_str = r["raw_json"] if "raw_json" in r.keys() else None
    if raw_str and raw_str != "{}":
        try:
            parsed = json.loads(raw_str)
            if isinstance(parsed, dict):
                payload.update(parsed)
        except json.JSONDecodeError:
            pass

    geo = {"lat": r["lat"], "lon": r["lon"]} if r["lat"] is not None and r["lon"] is not None else None
    payload.update(
        {
            "id": r["id"],
            "cod_aff_form": r["cod_aff_form"],
            "cod_uai": r["cod_uai"],
            "session": r["session"],
            "university_id": r["university_id"],
            "g_ea_lib_vx": r["institution_name"],
            "contrat_etab": r["contrat_etab"],
            "is_public": bool(r["is_public"]),
            "fili": r["fili"],
            "select_form": r["select_form"],
            "is_selective": bool(r["is_selective"]),
            "lib_for_voe_ins": r["program_name"],
            "lib_comp_voe_ins": r["full_label"],
            "form_lib_voe_acc": r["form_label"],
            "detail_forma": r["detail_label"],
            "ville_etab": r["city"],
            "dep": r["department_code"],
            "dep_lib": r["department_name"],
            "region_etab_aff": r["region"],
            "acad_mies": r["academy"],
            "g_olocalisation_des_formations": geo,
            "capa_fin": r["capacity"],
            "voe_tot": r["applicants_total"],
            "prop_tot": r["offers_total"],
            "acc_tot": r["accepted_total"],
            "taux_acces_ens": r["access_rate"],
            "pct_f": r["pct_women"],
            "pct_bours": r["pct_scholarship"],
            "pct_neobac": r["pct_neobac"],
            "pct_sansmention": r["pct_no_mention"],
            "pct_ab": r["pct_mention_ab"],
            "pct_b": r["pct_mention_b"],
            "pct_tb": r["pct_mention_tb"],
            "pct_tbf": r["pct_mention_tbf"],
            "part_acces_gen": r["part_acces_gen"],
            "part_acces_tec": r["part_acces_tec"],
            "part_acces_pro": r["part_acces_pro"],
            "lien_form_psup": r["parcoursup_url"],
            "etablissement_id_paysage": r["paysage_id"],
            "synced_at": r["synced_at"],
        }
    )
    return payload


def _build_local_parcoursup_where(
    *,
    q: str | None,
    city: str | None,
    fili: str | None,
    is_public: int | None,
    cod_uai: str | None,
    session: str | None,
) -> tuple[str, list[Any]]:
    clauses = [_SQL_TRUE]
    params: list[Any] = []
    if session and session.strip().lower() != "all":
        clauses.append("session = ?")
        params.append(session.strip())
    elif not (session and session.strip().lower() == "all"):
        clauses.append("session = COALESCE((SELECT MAX(session) FROM parcoursup_formations), '')")

    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(institution_name LIKE ? OR program_name LIKE ? OR city LIKE ? OR fili LIKE ? OR department_name LIKE ?)")
        params.extend([like] * 5)
    if city and city.strip():
        clauses.append("LOWER(city) LIKE ?")
        params.append(f"%{city.strip().lower()}%")
    if fili and fili.strip():
        fili_items = [item.strip() for item in fili.split(",") if item.strip()]
        if fili_items:
            clauses.append("(" + " OR ".join("LOWER(fili) LIKE ?" for _ in fili_items) + ")")
            params.extend(f"%{item.lower()}%" for item in fili_items)
    if is_public is not None:
        clauses.append("is_public = ?")
        params.append(int(is_public))
    if cod_uai and cod_uai.strip():
        clauses.append("cod_uai = ?")
        params.append(cod_uai.strip())
    return _SQL_AND.join(clauses), params


def query_local_parcoursup(
    conn: sqlite3.Connection,
    *,
    limit: int = 10,
    offset: int = 0,
    q: str | None = None,
    city: str | None = None,
    fili: str | None = None,
    is_public: int | None = None,
    cod_uai: str | None = None,
    session: str | None = None,
) -> dict[str, Any]:
    """Query locally stored Parcoursup formations from SQLite."""
    where_sql, params = _build_local_parcoursup_where(
        q=q, city=city, fili=fili, is_public=is_public, cod_uai=cod_uai, session=session
    )
    total = conn.execute(
        f"SELECT COUNT(*) FROM parcoursup_formations WHERE {where_sql}",
        params,
    ).fetchone()[0]

    safe_limit = max(1, min(int(limit), 500))
    safe_offset = max(0, int(offset))
    rows = conn.execute(
        f"""
        SELECT * FROM parcoursup_formations
        WHERE {where_sql}
        ORDER BY COALESCE(capacity, 0) DESC, institution_name ASC, id ASC
        LIMIT ? OFFSET ?
        """,
        [*params, safe_limit, safe_offset],
    ).fetchall()

    return {
        "total_count": int(total),
        "source": "local_db",
        "results": [format_parcoursup_row(r) for r in rows],
    }


def _build_remote_parcoursup_where(
    *,
    city: str | None,
    fili: str | None,
    is_public: int | None,
    cod_uai: str | None,
) -> str | None:
    where_parts: list[str] = []
    if city and city.strip():
        where_parts.append(f'ville_etab LIKE "%{_odsql_escape(city.strip())}%"')
    if fili and fili.strip():
        fili_items = [_odsql_escape(item.strip()) for item in fili.split(",") if item.strip()]
        if fili_items:
            where_parts.append("(" + " OR ".join(f'fili LIKE "%{item}%"' for item in fili_items) + ")")
    if is_public is not None:
        where_parts.append('contrat_etab = "Public"' if int(is_public) == 1 else 'contrat_etab != "Public"')
    if cod_uai and cod_uai.strip():
        where_parts.append(f'cod_uai = "{_odsql_escape(cod_uai.strip())}"')
    return _SQL_AND.join(where_parts) if where_parts else None


def query_parcoursup_with_fallback(
    conn: sqlite3.Connection,
    *,
    limit: int = 10,
    offset: int = 0,
    q: str | None = None,
    city: str | None = None,
    fili: str | None = None,
    is_public: int | None = None,
    cod_uai: str | None = None,
    session: str | None = None,
    allow_remote_fallback: bool = True,
) -> dict[str, Any]:
    """Query local Parcoursup DB first, falling back to live OpenDataSoft API if empty."""
    local_total = conn.execute("SELECT COUNT(*) FROM parcoursup_formations").fetchone()[0]
    if local_total > 0 or not allow_remote_fallback:
        return query_local_parcoursup(
            conn,
            limit=limit,
            offset=offset,
            q=q,
            city=city,
            fili=fili,
            is_public=is_public,
            cod_uai=cod_uai,
            session=session,
        )

    where_expr = _build_remote_parcoursup_where(city=city, fili=fili, is_public=is_public, cod_uai=cod_uai)
    try:
        raw = fetch_parcoursup_records(
            limit=limit,
            offset=offset,
            q=q.strip() if q and q.strip() else None,
            where=where_expr,
            timeout=8,
        )
        results = raw.get("results") or []
        return {
            "total_count": int(raw.get("total_count") or len(results)),
            "source": "remote_api",
            "results": results,
        }
    except Exception:
        # Optional remote fallback should never break the local endpoint when upstream is unavailable/mocked.
        return {
            "total_count": 0,
            "source": "local_db",
            "results": [],
        }


def _decode_raw_row(r: sqlite3.Row) -> dict[str, Any]:
    data = json.loads(r["raw_json"] or "{}")
    data["id"] = r["id"]
    if "university_id" in r.keys():
        data["university_id"] = r["university_id"]
    data["synced_at"] = r["synced_at"]
    return data


def query_local_cartography(
    conn: sqlite3.Connection,
    *,
    limit: int = 20,
    offset: int = 0,
    q: str | None = None,
    etab_uai: str | None = None,
) -> dict[str, Any]:
    """Query locally stored Parcoursup cartography rows from SQLite."""
    clauses = [_SQL_TRUE]
    params: list[Any] = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(etab_nom LIKE ? OR commune LIKE ? OR departement LIKE ? OR raw_json LIKE ?)")
        params.extend([like, like, like, like])
    if etab_uai and etab_uai.strip():
        clauses.append("etab_uai = ?")
        params.append(etab_uai.strip())
    where_sql = _SQL_AND.join(clauses)
    total = conn.execute(f"SELECT COUNT(*) FROM parcoursup_cartography WHERE {where_sql}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT * FROM parcoursup_cartography WHERE {where_sql} ORDER BY annee DESC, id ASC LIMIT ? OFFSET ?",
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))],
    ).fetchall()
    return {"total_count": int(total), "source": "local_db", "results": [_decode_raw_row(r) for r in rows]}


def query_local_apprenticeships(
    conn: sqlite3.Connection,
    *,
    limit: int = 20,
    offset: int = 0,
    q: str | None = None,
    cod_uai: str | None = None,
) -> dict[str, Any]:
    """Query locally stored Parcoursup apprenticeship rows from SQLite."""
    clauses = [_SQL_TRUE]
    params: list[Any] = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(institution_name LIKE ? OR program_name LIKE ? OR city LIKE ?)")
        params.extend([like, like, like])
    if cod_uai and cod_uai.strip():
        clauses.append("cod_uai = ?")
        params.append(cod_uai.strip())
    where_sql = _SQL_AND.join(clauses)
    total = conn.execute(f"SELECT COUNT(*) FROM parcoursup_apprenticeships WHERE {where_sql}", params).fetchone()[0]
    rows = conn.execute(
        f"""
        SELECT * FROM parcoursup_apprenticeships
        WHERE {where_sql}
        ORDER BY session DESC, COALESCE(capacity, 0) DESC, id ASC
        LIMIT ? OFFSET ?
        """,
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))],
    ).fetchall()
    return {"total_count": int(total), "source": "local_db", "results": [_decode_raw_row(r) for r in rows]}


def query_local_specialties(
    conn: sqlite3.Connection,
    *,
    limit: int = 20,
    offset: int = 0,
    q: str | None = None,
) -> dict[str, Any]:
    """Query locally stored Parcoursup high-school specialty (doublette) stats from SQLite."""
    clauses = [_SQL_TRUE]
    params: list[Any] = []
    if q and q.strip():
        like = f"%{q.strip()}%"
        clauses.append("(doublette LIKE ? OR formation LIKE ? OR regroupement LIKE ?)")
        params.extend([like, like, like])
    where_sql = _SQL_AND.join(clauses)
    total = conn.execute(f"SELECT COUNT(*) FROM parcoursup_specialties WHERE {where_sql}", params).fetchone()[0]
    rows = conn.execute(
        f"""
        SELECT * FROM parcoursup_specialties
        WHERE {where_sql}
        ORDER BY annee_du_bac DESC, COALESCE(acceptations, 0) DESC, id ASC
        LIMIT ? OFFSET ?
        """,
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))],
    ).fetchall()
    return {"total_count": int(total), "source": "local_db", "results": [_decode_raw_row(r) for r in rows]}


def fetch_european_institutions(
    *,
    limit: int = 25,
    page: int = 1,
    q: str | None = None,
    country_code: str | None = None,
    timeout: int = 10,
) -> dict[str, Any]:
    """Fetch European higher-education institutions from OpenAlex API."""
    filters = ["continent:europe", "type:education"]
    if country_code:
        clean_cc = country_code.strip().upper()
        if _COUNTRY_CODE_RE.fullmatch(clean_cc):
            filters.append(f"country_code:{clean_cc}")

    params: dict[str, Any] = {
        "filter": ",".join(filters),
        "per-page": max(1, min(int(limit), 100)),
        "page": max(1, int(page)),
        "sort": "cited_by_count:desc",
    }
    if q and q.strip():
        params["search"] = q.strip()

    response = requests.get(
        OPENALEX_INSTITUTIONS_URL,
        params=params,
        headers={"User-Agent": "UniSup/1.0 (mailto:contact@unisup.eu)"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()
    results = []
    for item in payload.get("results", []):
        geo = item.get("geo") or {}
        results.append(
            {
                "id": item.get("id"),
                "name": item.get("display_name") or "",
                "country_code": item.get("country_code") or geo.get("country_code") or "",
                "city": geo.get("city") or "",
                "lat": geo.get("latitude"),
                "lon": geo.get("longitude"),
                "website": item.get("homepage_url") or "",
                "works_count": item.get("works_count") or 0,
                "cited_by_count": item.get("cited_by_count") or 0,
            }
        )
    return {
        "total_count": int((payload.get("meta") or {}).get("count") or len(results)),
        "source": "openalex_europe",
        "results": results,
    }


if __name__ == "__main__":
    from . import db, seed_data

    db.init_db()
    with db.get_connection() as connection:
        seed_data.seed_demo_universities(connection)
        connection.commit()
        summary = sync_all_parcoursup_datasets(connection)
        print(json.dumps(summary, ensure_ascii=False, indent=2))
