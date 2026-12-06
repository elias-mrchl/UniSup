"""University suggestion engine: candidate preparation in Python + scoring in C (ctypes).

Pipeline (see ``run_c_search``):

1. **Candidates** - every university in the database (the whole EU register),
   narrowed by explicit filters only: category, country, free-text, diploma.
2. **Location** - the home town is resolved through the gazetteer (or explicit
   coordinates); target towns/regions become anchors. A *location score* and an
   optional hard ``max_distance_km`` bound use real great-circle distances.
3. **Pseudo-criteria** - location fit and study-field fit are injected into the
   C engine as ordinary numeric criteria, so they are weighted, shrunk towards
   neutral when unknown and ranked by exactly the same code as user criteria.
4. **C engine** - filters, bounds, coverage-shrunk weighted scoring, admission
   probability (only when there is data), prior + realism ranking.

Principles: unknown is neutral (never a silent zero, never a fake 50 %), word
boundary matching only (``textnorm``), hard filters are applied once and
reported in ``meta.notes`` rather than silently relaxed.
"""

from __future__ import annotations

import ctypes
import json
import math
import shutil
import subprocess
import threading
from pathlib import Path
import sqlite3
from typing import Any, Iterable, Mapping, Optional

from . import config, places
from .countries import normalize_country
from .eu_registry import _haversine_km, research_prior
from .i18n import msg, pick_localized
from .textnorm import contains_phrase, fold, query_tokens, tokens

_C_INT_MAX = 2_147_483_647

CRIT_TYPE_NUM = 0
CRIT_TYPE_BOOL = 1
CRIT_TYPE_ENUM = 2

# Synthetic criterion ids (negative: never collide with database ids).
PSEUDO_LOCATION_ID = -1
PSEUDO_FIELD_ID = -2

# Ranking constants (kept in one place; documented in README "Suggestion algorithm").
PRIOR_WEIGHT_POINTS = 4.0      # max +/- points a prestige/size prior may move a ranking
REALISM_WEIGHT = 0.35          # max share of the score removed for a hopeless admission
DEFAULT_LOCATION_WEIGHT = 1.0  # home known, no stated distance preference
DEFAULT_LOCATION_WEIGHT_STATED = 2.5
DEFAULT_FIELD_WEIGHT = 3.0
LOCATION_NEAR_KM = 30.0        # within commuting range = full score
LOCATION_DECAY_KM = 400.0      # e-folding distance beyond that

ADMISSION_UNKNOWN = -1.0

# Dynamic criteria that also exist as plain columns: fall back to the column when a
# university has no dedicated value (the importer stores no per-criterion rows).
BASE_COLUMN_FALLBACKS: dict[str, tuple[str, Optional[str]]] = {
    # criterion code -> (universities column, flag column that must be truthy or None)
    "tuition_annual_eur": ("tuition_annual_eur", None),
    "acceptance_rate_pct": ("acceptance_rate", "has_admission_data"),
}

MAX_RESULTS = 1000

# Whole-token keywords per study field (folded). Used on names/summaries/programme labels.
FIELD_KEYWORDS: dict[str, frozenset[str]] = {
    "cs_ai": frozenset(
        # not "numerique" or "digital" alone: "modelisation numerique" is surveying, "contenus
        # numeriques" is media, "digital marketing" is business. Their computing uses are phrases.
        "informatique informatik informatica computer computing computational data logiciel software "
        "cybersecurite cyber reseaux telecom telecommunications artificial intelligence ia ai developpeur "
        "informatyki informatiky tietotekniikka".split()
    ),
    "engineering": frozenset(
        "ingenieur ingenieurs ingenieria ingegneria engineering engineer technology technologie technical technische "
        "technik tecnologico politecnico polytechnic polytechnique polytechnica mecanique electronique industriel "
        "aeronautique genie insa centrale mines".split()
    ),
    "business": frozenset(
        "commerce management gestion economie economics economia economy finance marketing comptabilite business "
        "betriebswirtschaft wirtschaft handel hec essec escp edhec kauffman bocconi administration".split()
    ),
    "health": frozenset(
        "sante medecine medicine medical medizin medicina health pharmacie pharmacy pharmacia infirmier nursing "
        "ifsi kine biologie biology biologia dentaire dental vet veterinary veterinaire pass las".split()
    ),
    "law": frozenset(
        "droit juridique law legal recht diritto derecho politique political politics politik politiques "
        "gouvernance governance iep".split()
    ),
    "arts": frozenset(
        "art arts kunst arte design architecture architektur architettura audiovisuel cinema film musique music "
        "musik musica mode fashion beaux conservatoire conservatory academy theatre".split()
    ),
    "humanities": frozenset(
        "lettres langues languages humanities geisteswissenschaften histoire history geographie geography "
        "psychologie psychology sociologie sociology philosophie philosophy education pedagogie pedagogical "
        "sociales social letras filosofia".split()
    ),
    "sciences": frozenset(
        # not "sciences" alone: Sciences Po, science politique, sciences humaines, science des donnees
        "mathematiques mathematics mathematik matematica physique physics physik fisica chimie chemistry chemie "
        "naturwissenschaften terre earth staps sport sports geologie biologie biology astronomie".split()
    ),
}

# Multi-word programme names (folded) that single words cannot catch: Epitech's only
# Parcoursup programme is "Expert(e) en technologies de l'information".
FIELD_PHRASES: dict[str, tuple[str, ...]] = {
    "cs_ai": (
        "technologies de l information", "technologie de l information", "systemes d information",
        "systeme d information", "science des donnees", "sciences des donnees", "analyse de donnees",
        "intelligence artificielle", "jeu video", "jeux video", "developpement web", "developpeur web",
        "developpement informatique", "developpement logiciel", "developpement d applications",
        "conception d applications", "programmation", "cloud computing", "information technology",
        "systemes numeriques", "services numeriques", "metiers du numerique", "ecole du numerique",
        "sciences du numerique", "ingenierie numerique", "transformation digitale",
    ),
    "law": ("sciences politiques", "science politique", "carrieres juridiques"),
    "health": ("soins infirmiers", "masso kinesitherapie", "sciences de la sante"),
    "business": ("gestion des entreprises", "commerce international", "relation client"),
    "arts": ("arts appliques", "metiers d art", "cinema d animation"),
    "sciences": (
        "sciences de la vie", "sciences de la terre", "sciences de la matiere", "sciences physiques",
        "sciences exactes", "sciences fondamentales", "sciences et technologies", "sciences du vivant",
        "sciences pour l ingenieur", "sciences de la lumiere", "sciences de l univers", "sciences naturelles",
        "natural sciences", "faculty of science", "faculte des sciences", "sciences et techniques",
    ),
}
# Schools whose name says the field (private computer-science schools).
FIELD_SCHOOL_NAMES: dict[str, frozenset[str]] = {
    "cs_ai": frozenset("epitech epita efrei esiea supinfo epsi esgi ynov ensimag isen hetic guardia eisti".split()),
}
FIELD_KEYWORDS = {
    field: words | frozenset(FIELD_PHRASES.get(field, ())) | FIELD_SCHOOL_NAMES.get(field, frozenset())
    for field, words in FIELD_KEYWORDS.items()
}
_ALL_PHRASES = tuple(sorted({p for ps in FIELD_PHRASES.values() for p in ps}))
# Programme wording that contains a field word but means something else, rewritten before
# matching (left: folded text, right: what it is).
_FALSE_FRIENDS: tuple[tuple[str, str], ...] = (
    ("economie sociale familiale", "esf"),  # social work BTS, not business
    ("activites physiques et sportives", "staps"),
    ("activites physiques", "sport"),  # BPJEPS, not physics
    ("education physique", "sport"),
    ("concours pass", "concours"),  # a business-school entrance exam, not the medicine year
    ("architectures en metal", "construction metallique"),  # building trade BTS
    ("modes de vie", "usages"),
    ("reseaux electriques", "electrotechnique"),
    ("reseaux sociaux", "communication"),
)


def _field_terms(text: object) -> set[str]:
    """Words of ``text`` plus the field phrases it contains, comparable with FIELD_KEYWORDS."""
    padded = f" {fold(text)} "
    for phrase, meaning in _FALSE_FRIENDS:
        padded = padded.replace(f" {phrase} ", f" {meaning} ")
    terms = set(padded.split())
    terms.update(p for p in _ALL_PHRASES if f" {p} " in padded)
    return terms


# Indirect evidence alone stays under the 50 a field search asks for (it still ranks).
INDIRECT_FIT_CAP = 45.0
# Share of a school's research that makes a field one of its own (Telecom Paris for computer
# science: yes; Centrale Lille at 13 %: no).
MAJOR_RESEARCH_SHARE = 0.25
# Below this many papers a research mix is noise (CNOUS, the student-housing agency: 6 papers).
MIN_RESEARCH_WORKS = 50

# Institution categories that already imply a study field.
CATEGORY_FIELD_HINT: dict[str, dict[str, float]] = {
    # below the 50 a field search asks for: a chemistry or textile engineering school is not a
    # computer-science school; one that is says so in its programmes, name or research.
    "engineering_school": {"engineering": 90.0, "cs_ai": 45.0, "sciences": 45.0},
    "business_school": {"business": 90.0, "law": 35.0},
    "medical_health": {"health": 90.0, "sciences": 40.0},
    "art_conservatory": {"arts": 92.0, "humanities": 40.0},
    "law_political": {"law": 90.0, "humanities": 50.0, "business": 35.0},
    "agricultural_vet": {"sciences": 75.0, "health": 55.0},
    "sports_staps": {"sciences": 60.0, "health": 45.0},
    "teacher_education": {"humanities": 85.0},
    "journalism_media": {"humanities": 60.0, "arts": 55.0},
    "hospitality_tourism": {"business": 70.0},
    "social_work": {"humanities": 70.0, "health": 40.0},
    "grande_ecole": {"engineering": 55.0, "business": 45.0},
}

DIPLOMA_CAT_FALLBACK: dict[str, tuple[str, ...]] = {
    "Licence": ("public_university", "private_university", "general_university"),
    "Bachelor": ("public_university", "private_university", "general_university", "applied_sciences"),
    "Master": ("public_university", "private_university", "general_university", "engineering_school", "business_school"),
    "BUT": ("applied_sciences",),
    "BTS": ("vocational_alternance", "applied_sciences"),
    "CPGE": ("grande_ecole",),
    "Ecole d'Ingénieur": ("engineering_school", "public_university", "general_university"),
    "Ecole de Commerce": ("business_school",),
    "PASS": ("medical_health", "public_university", "general_university"),
    "Licence_Las": ("medical_health", "public_university", "general_university"),
    "IFSI": ("medical_health",),
    "Art": ("art_conservatory",),
}

# --------------------------------------------------------------------------------------
# ctypes mirrors of c_engine/search_engine.h - field ORDER must match the header exactly.
# --------------------------------------------------------------------------------------


class CCriterionVal(ctypes.Structure):
    _fields_ = [
        ("criterion_id", ctypes.c_int),
        ("value_type", ctypes.c_int),
        ("num_val", ctypes.c_double),
        ("bool_val", ctypes.c_int),
    ]


class CUniversityItem(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_int),
        ("category_id", ctypes.c_int),
        ("is_public", ctypes.c_int),
        ("country_code", ctypes.c_char * 4),
        ("acceptance_rate", ctypes.c_double),
        ("min_grade", ctypes.c_double),
        ("tuition_eur", ctypes.c_double),
        ("num_criteria", ctypes.c_int),
        ("criteria", ctypes.POINTER(CCriterionVal)),
        ("sector_unknown", ctypes.c_int),
        ("admission_unknown", ctypes.c_int),
        ("tuition_estimated", ctypes.c_int),
        ("prior_offset", ctypes.c_double),
    ]


class CQueryPref(ctypes.Structure):
    _fields_ = [
        ("criterion_id", ctypes.c_int),
        ("value_type", ctypes.c_int),
        ("target_num", ctypes.c_double),
        ("bool_val", ctypes.c_int),
        ("weight", ctypes.c_double),
        ("higher_is_better", ctypes.c_int),
        ("enforce_bounds", ctypes.c_int),
        ("min_bound", ctypes.c_double),
        ("max_bound", ctypes.c_double),
        ("scale_span", ctypes.c_double),
    ]


class CSearchQuery(ctypes.Structure):
    _fields_ = [
        ("category_id", ctypes.c_int),
        ("public_filter", ctypes.c_int),
        ("country_code", ctypes.c_char * 4),
        ("student_grade", ctypes.c_double),
        ("max_budget", ctypes.c_double),
        ("max_results", ctypes.c_int),
        ("num_prefs", ctypes.c_int),
        ("prefs", ctypes.POINTER(CQueryPref)),
        ("prior_weight", ctypes.c_double),
        ("realism_weight", ctypes.c_double),
    ]


class CSearchResult(ctypes.Structure):
    _fields_ = [
        ("university_id", ctypes.c_int),
        ("match_score", ctypes.c_double),
        ("admission_prob", ctypes.c_double),
        ("rank_score", ctypes.c_double),
        ("coverage", ctypes.c_double),
        ("known_prefs", ctypes.c_int),
        ("unknown_prefs", ctypes.c_int),
    ]


_C_LIB: Optional[ctypes.CDLL] = None
_BUILD_LOCK = threading.Lock()
_BUILD_ATTEMPTED = False


def _try_build_c_engine() -> None:
    """Compile the shared library once when it is missing (fresh clone, build/ is git-ignored)."""
    global _BUILD_ATTEMPTED
    with _BUILD_LOCK:
        if _BUILD_ATTEMPTED:
            return
        _BUILD_ATTEMPTED = True
        engine_dir = config.PROJECT_ROOT / "c_engine"
        compiler = shutil.which("gcc") or shutil.which("cc")
        if not compiler or not (engine_dir / "search_engine.c").is_file():
            return
        out = Path(config.C_LIB_PATH)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [compiler, "-O2", "-std=c11", "-fPIC", "-shared", str(engine_dir / "search_engine.c"), "-o", str(out), "-lm"],
                check=True,
                capture_output=True,
                timeout=120,
            )
        except (OSError, subprocess.SubprocessError):
            return


def _c_engine_stale(lib_path: Path) -> bool:
    if not lib_path.exists():
        return True
    lib_mtime = lib_path.stat().st_mtime
    engine_dir = config.PROJECT_ROOT / "c_engine"
    for src in ("search_engine.c", "search_engine.h"):
        src_path = engine_dir / src
        if src_path.is_file() and src_path.stat().st_mtime > lib_mtime:
            return True
    return False


def load_c_engine() -> Optional[ctypes.CDLL]:
    """Load libunisup_search.so once (rebuilding if missing or stale) and configure its signature."""
    global _C_LIB
    if _C_LIB is not None:
        return _C_LIB
    lib_path = Path(config.C_LIB_PATH)
    if _c_engine_stale(lib_path):
        _try_build_c_engine()
    if not lib_path.exists():
        return None
    lib = ctypes.CDLL(str(lib_path))
    lib.search_universities.argtypes = [
        ctypes.POINTER(CUniversityItem),
        ctypes.c_int,
        ctypes.POINTER(CSearchQuery),
        ctypes.POINTER(CSearchResult),
    ]
    lib.search_universities.restype = ctypes.c_int
    _C_LIB = lib
    return _C_LIB


# --------------------------------------------------------------------------------------
# parsing helpers
# --------------------------------------------------------------------------------------


def _parse_int_range(val: Any, min_val: int, max_val: int) -> Optional[int]:
    if isinstance(val, bool):
        return None
    try:
        parsed = int(val)
    except (ValueError, TypeError):
        return None
    if parsed < min_val or parsed > max_val:
        return None
    return parsed


def _parse_finite_float(val: Any) -> Optional[float]:
    if isinstance(val, bool):
        return None
    try:
        parsed = float(val)
    except (ValueError, TypeError):
        return None
    return parsed if math.isfinite(parsed) else None


def _first_present(payload: Mapping[str, Any], *keys: str) -> tuple[bool, Any]:
    """(was any key present, its value) - an explicit null is an answer ("no limit")."""
    for key in keys:
        if key in payload:
            return True, payload[key]
    return False, None


def _grade_to_scale20(grade: float, scale: Any) -> Optional[float]:
    """Convert a grade given on another national scale to the canonical /20.

    ``scale`` is a maximum ("20", "10", "100", "30", "110", "4") or "de" for the German
    1.0 (best) - 5.0 (worst) scale where 4.0 is a pass.
    """
    if scale is None or str(scale).strip() == "":
        return grade
    text = str(scale).strip().lower()
    if text in ("de", "german", "1-5"):
        if not 1.0 <= grade <= 6.0:
            return None
        return max(0.0, 20.0 - (grade - 1.0) * (10.0 / 3.0))
    top = _parse_finite_float(text)
    if top is None or top <= 0:
        return None
    if grade < 0 or grade > top:
        return None
    return grade / top * 20.0


# --------------------------------------------------------------------------------------
# criteria metadata
# --------------------------------------------------------------------------------------


def _map_value_type(vtype: str) -> int:
    if vtype == "boolean":
        return CRIT_TYPE_BOOL
    if vtype == "enum":
        return CRIT_TYPE_ENUM
    return CRIT_TYPE_NUM


def _enum_index(options: list[str], raw: Any) -> float:
    if raw is None:
        return -1.0
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    s = str(raw).strip()
    return float(options.index(s)) if s in options else -1.0


def _load_criteria_meta(conn: sqlite3.Connection) -> tuple[dict[int, Any], dict[str, Any], dict[int, list[str]]]:
    rows = conn.execute("SELECT * FROM criteria_definitions").fetchall()
    by_id = {int(r["id"]): r for r in rows}
    by_code = {r["code"]: r for r in rows}
    enums = {int(r["id"]): json.loads(r["enum_options_json"] or "[]") for r in rows}
    return by_id, by_code, enums


# --------------------------------------------------------------------------------------
# candidate selection
# --------------------------------------------------------------------------------------


def _fetch_candidates(
    conn: sqlite3.Connection,
    text_filter: str,
    category_ids: Optional[list[int]],
    country_codes: Optional[list[str]],
    university_ids: Optional[list[int]] = None,
) -> list[sqlite3.Row]:
    where = ["1 = 1"]
    params: list[Any] = []
    if university_ids:
        where.append("u.id IN (%s)" % ",".join("?" for _ in university_ids))
        params.extend(university_ids)
    if category_ids:
        where.append("u.category_id IN (%s)" % ",".join("?" for _ in category_ids))
        params.extend(int(c) for c in category_ids)
    if country_codes:
        where.append("UPPER(u.country_code) IN (%s)" % ",".join("?" for _ in country_codes))
        params.extend(country_codes)
    for tok in query_tokens(text_filter):
        where.append("(' ' || u.search_text || ' ') LIKE ?")
        params.append(f"% {tok}%")
    return conn.execute(
        f"""
        SELECT u.*, c.code AS category_code, c.name_en AS cat_en, c.name_fr AS cat_fr
        FROM universities u
        JOIN university_categories c ON c.id = u.category_id
        WHERE {' AND '.join(where)}
        ORDER BY u.id ASC
        """,
        params,
    ).fetchall()


def _latest_psup_clause() -> str:
    return "session = COALESCE((SELECT MAX(session) FROM parcoursup_formations), '')"


def _diploma_filter(conn: sqlite3.Connection, rows: list[sqlite3.Row], diplomas: list[str]) -> list[sqlite3.Row]:
    """Keep universities offering one of the requested diplomas.

    Universities with Parcoursup formations are judged on their actual ``fili`` values;
    every other university (the rest of the EU, and French institutions without
    Parcoursup data) falls back to what its category implies.
    """
    wanted = set(diplomas)
    fallback_cats = {cat for d in diplomas for cat in DIPLOMA_CAT_FALLBACK.get(d, ())}
    fili_by_uni: dict[int, set[str]] = {}
    for r in conn.execute(
        f"SELECT university_id, fili FROM parcoursup_formations WHERE university_id IS NOT NULL AND {_latest_psup_clause()}"
    ).fetchall():
        fili_by_uni.setdefault(int(r["university_id"]), set()).add(r["fili"])
    kept = []
    for u in rows:
        formations = fili_by_uni.get(int(u["id"]))
        if formations is not None:
            ok = bool(formations & wanted)
        else:
            ok = u["category_code"] in fallback_cats
        if ok:
            kept.append(u)
    return kept


# Parcoursup lists BTS and CPGE classes under the lycée (secondary school) that teaches them,
# so the register holds thousands of lycées. They only belong in results for a student who
# asked for one of those two programmes, and only if the lycée actually runs it.
# --------------------------------------------------------------------------------------
# location
# --------------------------------------------------------------------------------------


def _valid_latlon(lat: Any, lon: Any) -> Optional[tuple[float, float]]:
    la, lo = _parse_finite_float(lat), _parse_finite_float(lon)
    if la is None or lo is None or not (-90.0 <= la <= 90.0) or not (-180.0 <= lo <= 180.0):
        return None
    return la, lo


def _resolve_home(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    user: Optional[Mapping[str, Any]],
) -> tuple[Optional[dict[str, Any]], list[dict[str, str]]]:
    notes: list[dict[str, str]] = []
    country = normalize_country(payload.get("home_country") or (user.get("home_country") if user else "") or "")
    explicit = _valid_latlon(payload.get("home_lat"), payload.get("home_lon"))
    city_raw = payload.get("home_city") if "home_city" in payload else (user.get("home_city") if user else "")
    city = str(city_raw or "").strip()
    if explicit:
        return {
            "lat": explicit[0], "lon": explicit[1], "name": city, "country": country,
            "source": "explicit", "ambiguous": False,
        }, notes
    if not city:
        return None, notes
    hit = places.resolve_home(conn, city, country or None)
    if hit is None and country:
        hit = places.resolve_home(conn, city, None)
    if hit is None:
        notes.append({"code": "home_unresolved", "detail": city})
        return None, notes
    return dict(hit), notes


def _location_score(distance_km: float) -> float:
    """100 within commuting range, then exponential decay (~78 at 130 km, ~41 at 430 km, ~8 at 1000 km)."""
    if distance_km <= LOCATION_NEAR_KM:
        return 100.0
    return 100.0 * math.exp(-(distance_km - LOCATION_NEAR_KM) / LOCATION_DECAY_KM)


def _uni_matches_place(u: sqlite3.Row, target_fold: str, gaz: places.Gazetteer, psup_places: dict[int, set[str]]) -> bool:
    cc = str(u["country_code"] or "").upper()
    city_fold = u["city_norm"] or fold(u["city"])
    if target_fold in gaz.spellings(cc, city_fold):
        return True
    if contains_phrase(u["city"], target_fold) or contains_phrase(u["region"], target_fold):
        return True
    return any(contains_phrase(p, target_fold) for p in psup_places.get(int(u["id"]), ()))


# How far from a town's centre a school that names the town can be (Paris and its suburbs).
TARGET_TOWN_RADIUS_KM = 40.0


def _target_anchors(
    conn: sqlite3.Connection,
    rows: list[sqlite3.Row],
    targets: list[str],
    country_hint: Optional[str],
) -> tuple[list[tuple[float, float]], set[int], list[dict[str, str]]]:
    """Resolve target towns/regions to (anchor coordinates, ids of universities located there)."""
    notes: list[dict[str, str]] = []
    gaz = places.get_gazetteer()
    psup_places: dict[int, set[str]] = {}
    for r in conn.execute(
        f"SELECT DISTINCT university_id, city, region, department_name FROM parcoursup_formations "
        f"WHERE university_id IS NOT NULL AND {_latest_psup_clause()}"
    ).fetchall():
        bucket = psup_places.setdefault(int(r["university_id"]), set())
        bucket.update(x for x in (r["city"], r["region"], r["department_name"]) if x)
    anchors: list[tuple[float, float]] = []
    inside: set[int] = set()
    for raw in targets:
        target_fold = fold(raw)
        if not target_fold:
            continue
        matched = [u for u in rows if _uni_matches_place(u, target_fold, gaz, psup_places)]
        hit = places.resolve_home(conn, raw, country_hint)
        if hit:
            # A school whose address only mentions the town (Le Touquet-Paris-Plage) or whose
            # coordinates are far from it is not in it, and must not pull its own surroundings
            # into the search as an extra centre.
            here = (float(hit["lat"]), float(hit["lon"]))
            matched = [
                u for u in matched
                if u["lat"] is None or u["lon"] is None
                or _haversine_km(here[0], here[1], float(u["lat"]), float(u["lon"])) <= TARGET_TOWN_RADIUS_KM
            ]
        found = bool(matched) or bool(hit)
        for u in matched:
            inside.add(int(u["id"]))
            if u["lat"] is not None and u["lon"] is not None:
                anchors.append((float(u["lat"]), float(u["lon"])))
        if hit:
            anchors.append((float(hit["lat"]), float(hit["lon"])))
        if not found:
            notes.append({"code": "target_unresolved", "detail": str(raw)})
    # Schools in the same street give the same distances: one anchor per ~1 km cell keeps
    # a big city (Paris: ~900 schools) from costing millions of distance computations.
    cells: dict[tuple[float, float], tuple[float, float]] = {}
    for a in anchors:
        cells.setdefault((round(a[0], 2), round(a[1], 2)), a)
    return list(cells.values()), inside, notes


# --------------------------------------------------------------------------------------
# field fit
# --------------------------------------------------------------------------------------


def _profile_fit(share: float, works: Optional[int]) -> float:
    """Concentration (how much of its research is this field) blended with absolute volume."""
    concentration = 100.0 * min(1.0, math.sqrt(max(0.0, share) / 0.30))
    if not works or works <= 0:
        return concentration
    volume = min(100.0, math.log10(1.0 + share * works) / math.log10(30000.0) * 100.0)
    return 0.6 * concentration + 0.4 * volume


def _has_keyword(words: set[str], keywords: frozenset[str]) -> bool:
    """Whole-word match that also accepts plural and feminine forms: Parcoursup writes
    "Services informatiques", "Carrieres juridiques", "Humanites numeriques"."""
    for w in words:
        if w in keywords:
            return True
        if len(w) > 4 and w[-1] in "sxe" and w[:-1] in keywords:
            return True
        if len(w) > 5 and w.endswith("es") and w[:-2] in keywords:
            return True
    return False


def _best_field_fit(u: sqlite3.Row, fields: list[str], psup_tokens: Optional[set[str]]) -> Optional[float]:
    """0-100 fit of one university for the best of the requested study fields.

    Evidence, strongest first: the field's share of the institution's research output (an
    unbiased works-based mix), programme labels (Parcoursup), the institution category, and -
    only when no research profile exists - whole-word keywords in its name/summary.
    Returns None when nothing at all is known (the engine then scores it neutrally).
    """
    try:
        profile = json.loads(u["field_profile_json"] or "{}")
    except (TypeError, ValueError):
        profile = {}
    if not isinstance(profile, dict):
        profile = {}
    name_tokens = None if profile else _field_terms(f"{u['name_en']} {u['name_fr']} {u['summary_en']} {u['summary_fr']}")
    own_name = set(tokens(f"{u['name_en']} {u['name_fr']}"))
    category_hint = CATEGORY_FIELD_HINT.get(u["category_code"], {})
    specialised = u["category_code"] in CATEGORY_FIELD_HINT

    best: Optional[float] = None
    for field in fields:
        evidence: list[float] = []  # indirect: research output, secondary category hints
        direct: list[float] = []  # what the school teaches or calls itself
        share = 0.0
        if profile:
            share = float(profile.get(field, 0.0) or 0.0)
            # A field absent from the research mix is weak evidence (teaching != publishing).
            evidence.append(max(10.0, _profile_fit(share, u["research_works"])) if share > 0 else 10.0)
        hint = category_hint.get(field)
        if hint is not None:
            (direct if hint >= 85.0 else evidence).append(hint)
        keywords = FIELD_KEYWORDS.get(field, frozenset())
        if name_tokens is not None and _has_keyword(name_tokens, keywords):
            direct.append(75.0)
        if psup_tokens and _has_keyword(psup_tokens, keywords):
            direct.append(85.0)
        if own_name & FIELD_SCHOOL_NAMES.get(field, frozenset()):
            direct.append(90.0)
        # Publishing in a field is not teaching it (a business school writes computer-science
        # papers), and a category's side fields are guesses. On their own they stay under the bar,
        # unless the field is a big part of the school's research.
        # A big foreign university's research mix is all we know about it, and it publishes in
        # everything it teaches. A French school that teaches the field is on Parcoursup.
        trusted = not psup_tokens and int(u["research_works"] or 0) >= MIN_RESEARCH_WORKS and (
            share >= MAJOR_RESEARCH_SHARE or (not specialised and str(u["country_code"] or "").upper() != "FR")
        )
        if evidence and not direct and not trusted:
            evidence = [min(max(evidence), INDIRECT_FIT_CAP)]
        evidence += direct
        if evidence:
            score = max(evidence)
            best = score if best is None else max(best, score)
    return best


def _psup_tokens_by_uni(conn: sqlite3.Connection) -> dict[int, set[str]]:
    out: dict[int, set[str]] = {}
    for r in conn.execute(
        f"""
        SELECT university_id,
               group_concat(DISTINCT coalesce(program_name, '') || ' ' || coalesce(form_label, '') || ' '
                                     || coalesce(detail_label, '') || ' '
                                     -- full_label starts with the school's own name: keep only the programme
                                     || replace(coalesce(full_label, ''), coalesce(institution_name, ''), '')) AS txt
        FROM parcoursup_formations
        WHERE university_id IS NOT NULL AND {_latest_psup_clause()}
        GROUP BY university_id
        """
    ).fetchall():
        out[int(r["university_id"])] = _field_terms(r["txt"])
    return out


# --------------------------------------------------------------------------------------
# building C inputs
# --------------------------------------------------------------------------------------


def _build_single_c_pref(
    p: Mapping[str, Any],
    cdef: sqlite3.Row,
    enum_opts: list[str],
) -> Optional[CQueryPref]:
    cid = int(cdef["id"])
    vtype = _map_value_type(cdef["value_type"])
    min_b, max_b = p.get("min_bound"), p.get("max_bound")
    enforce = 1 if (min_b is not None or max_b is not None) else 0
    span = 100.0
    if cdef["min_val"] is not None and cdef["max_val"] is not None:
        span = max(1.0, float(cdef["max_val"]) - float(cdef["min_val"]))

    t_num, b_val = 0.0, 0
    if vtype == CRIT_TYPE_BOOL:
        if p.get("target_bool") is None:
            return None
        b_val = int(bool(p["target_bool"]))
    elif vtype == CRIT_TYPE_ENUM:
        raw_enum = p.get("target_text") if p.get("target_text") is not None else p.get("target_num")
        t_num = _enum_index(enum_opts, raw_enum)
        if t_num < 0:
            return None
    elif p.get("target_num") is not None:
        t_num = float(p["target_num"])
    elif int(cdef["higher_is_better"]) > 0 and cdef["max_val"] is not None:
        t_num = float(cdef["max_val"])
    elif int(cdef["higher_is_better"]) < 0 and cdef["min_val"] is not None:
        t_num = float(cdef["min_val"])
    elif not enforce:
        return None

    return CQueryPref(
        criterion_id=cid,
        value_type=vtype,
        target_num=t_num,
        bool_val=b_val,
        weight=float(p.get("weight", cdef["default_weight"])),
        higher_is_better=int(cdef["higher_is_better"]),
        enforce_bounds=enforce,
        min_bound=float(min_b) if min_b is not None else -1e12,
        max_bound=float(max_b) if max_b is not None else 1e12,
        scale_span=span,
    )


def _build_c_prefs(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    user: Optional[Mapping[str, Any]],
    defs_by_id: dict[int, Any],
    defs_by_code: dict[str, Any],
    enum_cache: dict[int, list[str]],
) -> list[CQueryPref]:
    raw_prefs = payload.get("preferences")
    if isinstance(raw_prefs, list):
        raw_prefs = raw_prefs[:200]
    if raw_prefs is None and user is not None:
        raw_prefs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM user_preferences WHERE user_id = ?", (user["id"],)
            ).fetchall()
        ]

    parsed: list[CQueryPref] = []
    for p in raw_prefs or []:
        if not isinstance(p, Mapping):
            continue
        try:
            raw_cid = p.get("criterion_id")
            if raw_cid is not None:
                if isinstance(raw_cid, bool):
                    continue
                cdef = defs_by_id.get(int(raw_cid))
            else:
                cdef = defs_by_code.get(str(p.get("code", "")))
            if not cdef:
                continue
            built = _build_single_c_pref(p, cdef, enum_cache.get(int(cdef["id"]), []))
        except (TypeError, ValueError):
            continue
        if built is not None:
            parsed.append(built)
    return parsed


def _prior_offset(u: sqlite3.Row) -> float:
    """Deviation (-50..+50) from neutral of a small prestige/size prior: research output + enrolment."""
    parts: list[tuple[float, float]] = []
    if u["research_works"]:
        parts.append((research_prior(int(u["research_works"])), 0.75))
    if u["students"]:
        size = max(0.0, min(100.0, (math.log10(max(1, int(u["students"]))) - 2.5) / 2.2 * 100.0))
        parts.append((size, 0.25))
    if not parts:
        return 0.0
    total = sum(w for _, w in parts)
    return sum(v * w for v, w in parts) / total - 50.0


def _fallback_value(u: sqlite3.Row, code: str) -> Optional[float]:
    column = BASE_COLUMN_FALLBACKS.get(code)
    if not column:
        return None
    name, flag = column
    if flag and not u[flag]:
        return None
    value = u[name]
    return float(value) if value is not None else None


def _build_c_universities(
    conn: sqlite3.Connection,
    uni_rows: list[sqlite3.Row],
    defs_by_id: dict[int, Any],
    enum_cache: dict[int, list[str]],
    pref_crit_ids: set[int],
    pseudo_values: dict[int, dict[int, float]],
) -> tuple[Any, list[Any]]:
    uni_ids = {int(u["id"]) for u in uni_rows}
    real_ids = {cid for cid in pref_crit_ids if cid > 0}
    vals_by_uni: dict[int, list[sqlite3.Row]] = {}
    if real_ids:
        placeholders = ",".join("?" for _ in real_ids)
        sql = f"SELECT * FROM university_criteria_values WHERE criterion_id IN ({placeholders})"
        for vr in conn.execute(sql, tuple(real_ids)).fetchall():
            uid = int(vr["university_id"])
            if uid in uni_ids:
                vals_by_uni.setdefault(uid, []).append(vr)

    c_unis = (CUniversityItem * len(uni_rows))()
    keepalive: list[Any] = []
    for idx, u in enumerate(uni_rows):
        uid = int(u["id"])
        built: list[CCriterionVal] = []
        have: set[int] = set()
        for vr in vals_by_uni.get(uid, []):
            cid = int(vr["criterion_id"])
            cdef = defs_by_id.get(cid)
            vtype = _map_value_type(cdef["value_type"]) if cdef else CRIT_TYPE_NUM
            # A stored row with no value of its own is unknown, not zero.
            if vtype == CRIT_TYPE_NUM and vr["num_value"] is None:
                continue
            if vtype == CRIT_TYPE_BOOL and vr["bool_value"] is None:
                continue
            if vtype == CRIT_TYPE_ENUM and vr["text_value"] is None:
                continue
            num_val = float(vr["num_value"]) if vr["num_value"] is not None else 0.0
            if vtype == CRIT_TYPE_ENUM:
                num_val = _enum_index(enum_cache.get(cid, []), vr["text_value"])
            built.append(
                CCriterionVal(
                    criterion_id=cid,
                    value_type=vtype,
                    num_val=num_val,
                    bool_val=int(vr["bool_value"]) if vr["bool_value"] is not None else 0,
                )
            )
            have.add(cid)
        for cid in real_ids - have:
            cdef = defs_by_id.get(cid)
            fb = _fallback_value(u, cdef["code"]) if cdef else None
            if fb is not None:
                built.append(CCriterionVal(criterion_id=cid, value_type=CRIT_TYPE_NUM, num_val=fb, bool_val=0))
        for pseudo_id, per_uni in pseudo_values.items():
            if uid in per_uni:
                built.append(CCriterionVal(criterion_id=pseudo_id, value_type=CRIT_TYPE_NUM, num_val=per_uni[uid], bool_val=0))
        c_vals = (CCriterionVal * max(1, len(built)))()
        for j, cv in enumerate(built):
            c_vals[j] = cv
        keepalive.append(c_vals)
        sector_known = bool(u["sector_known"])
        c_unis[idx] = CUniversityItem(
            id=uid,
            category_id=int(u["category_id"]),
            is_public=int(u["is_public"]),
            country_code=str(u["country_code"] or "").upper()[:3].encode("ascii", "ignore"),
            acceptance_rate=float(u["acceptance_rate"] or 0.0),
            min_grade=float(u["min_grade"] or 0.0),
            tuition_eur=float(u["tuition_annual_eur"] or 0.0),
            num_criteria=len(built),
            criteria=c_vals,
            sector_unknown=0 if sector_known else 1,
            admission_unknown=0 if u["has_admission_data"] else 1,
            tuition_estimated=1 if u["tuition_is_estimate"] else 0,
            prior_offset=_prior_offset(u),
        )
    return c_unis, keepalive


def _admission_band(prob: Optional[float]) -> Optional[str]:
    if prob is None:
        return None
    if prob >= 70.0:
        return "safe"
    if prob >= 35.0:
        return "target"
    return "reach"


def _format_result(
    res: Any,
    u: sqlite3.Row,
    lang: str,
    extras: Mapping[str, Any],
) -> dict[str, Any]:
    prob = None if res.admission_prob < 0 else round(res.admission_prob, 2)
    has_admission = bool(u["has_admission_data"])
    item: dict[str, Any] = {
        "id": u["id"],
        "slug": u["slug"],
        "name": pick_localized(u, "name", lang),
        "country_code": u["country_code"],
        "city": u["city"],
        "region": u["region"],
        "lat": u["lat"],
        "lon": u["lon"],
        "category_id": u["category_id"],
        "category_code": u["category_code"],
        "category_name": pick_localized(u, "cat", lang),
        "is_public": bool(u["is_public"]) if u["sector_known"] else None,
        "sector_known": bool(u["sector_known"]),
        "acceptance_rate": u["acceptance_rate"] if has_admission else None,
        "min_grade": u["min_grade"] if has_admission else None,
        "has_admission_data": has_admission,
        "tuition_annual_eur": u["tuition_annual_eur"],
        "tuition_is_estimate": bool(u["tuition_is_estimate"]),
        "students": u["students"],
        "website": u["website"],
        "match_score": round(res.match_score, 2),
        "rank_score": round(res.rank_score, 2),
        "admission_probability": prob,
        "admission_band": _admission_band(prob),
        "coverage": round(res.coverage, 2),
        "known_criteria": res.known_prefs,
        "unknown_criteria": res.unknown_prefs,
    }
    item.update(extras)
    return item


# --------------------------------------------------------------------------------------
# public entry point
# --------------------------------------------------------------------------------------


def _string_list(payload: Mapping[str, Any], key: str) -> Optional[list[str]]:
    raw = payload.get(key)
    if raw is None:
        return []
    if not isinstance(raw, list) or len(raw) > 50:
        return None
    return [str(x).strip()[:120] for x in raw if str(x).strip()]


def run_c_search(
    conn: sqlite3.Connection,
    payload: Mapping[str, Any],
    lang: str,
    user: Optional[Mapping[str, Any]] = None,
) -> tuple[int, dict[str, Any]]:
    """Rank the EU university register for one student and return the best matches."""
    lib = load_c_engine()
    if lib is None:
        return 503, {"error": msg("c_engine_unavailable", lang)}
    bad = (400, {"error": msg("bad_request", lang)})

    # Up to 1,000: the Explore list shows every school in a big city (Paris has ~650).
    limit = _parse_int_range(payload.get("limit", 50), 1, MAX_RESULTS)
    if limit is None:
        return bad

    c_category_id = -1
    if payload.get("category_id") is not None:
        c_category_id = _parse_int_range(payload.get("category_id"), 0, _C_INT_MAX)
        if c_category_id is None:
            return bad

    diplomas = _string_list(payload, "diplomas")
    fields = _string_list(payload, "fields")
    target_cities = _string_list(payload, "target_cities")
    if diplomas is None or fields is None or target_cities is None:
        return bad
    prefer_city = str(payload.get("prefer_city") or "").strip()
    if prefer_city and prefer_city not in target_cities:
        target_cities.append(prefer_city)  # legacy parameter: same meaning as a target town

    raw_cat_ids = payload.get("category_ids")
    cat_ids: list[int] = []
    if isinstance(raw_cat_ids, list):
        for x in raw_cat_ids[:50]:
            parsed_cid = _parse_int_range(x, 0, _C_INT_MAX)
            if parsed_cid is not None:
                cat_ids.append(parsed_cid)
    if c_category_id >= 0:
        cat_ids = [c_category_id]
    country_codes: list[str] = []
    raw_countries = payload.get("country_codes")
    if isinstance(raw_countries, list):
        country_codes = [c for c in (normalize_country(x) for x in raw_countries) if c]
    single_country = normalize_country(payload.get("country_code") or "")
    if single_country and single_country not in country_codes:
        country_codes.append(single_country)

    # ---- numeric parameters -------------------------------------------------------
    present, raw_dist = _first_present(payload, "max_distance_km")
    max_dist: Optional[float] = None
    if present and raw_dist is not None:
        max_dist = _parse_finite_float(raw_dist)
        if max_dist is None or max_dist < 0:
            return bad

    student_grade = -1.0
    grade_present, raw_grade = _first_present(payload, "student_grade", "grade_avg")
    if not grade_present and user is not None:
        raw_grade = user.get("grade_avg")
        grade_scale = None
    else:
        grade_scale = payload.get("grade_scale") or payload.get("student_grade_max")
    if raw_grade is not None:
        g_val = _parse_finite_float(raw_grade)
        if g_val is None:
            return bad
        g20 = _grade_to_scale20(g_val, grade_scale)
        if g20 is None:
            return bad
        student_grade = g20

    max_budget = -1.0
    budget_present, raw_budget = _first_present(payload, "max_budget_eur", "budget_max_eur")
    if not budget_present and user is not None:
        raw_budget = user.get("budget_max_eur")
    if raw_budget is not None:
        b_val = _parse_finite_float(raw_budget)
        if b_val is None or b_val < 0:
            return bad
        max_budget = b_val

    pub_raw = payload.get("is_public")
    public_filter = -1 if pub_raw is None else (1 if pub_raw in (True, 1, "1", "true", "True") else 0)

    # ---- candidates ----------------------------------------------------------------
    raw_uni_ids = payload.get("university_ids")
    uni_ids: list[int] = []
    if isinstance(raw_uni_ids, list):
        for x in raw_uni_ids[:200]:
            if isinstance(x, int) and not isinstance(x, bool) and 1 <= x <= _C_INT_MAX:
                uni_ids.append(x)
    uni_rows = _fetch_candidates(conn, str(payload.get("query", "")).strip(), cat_ids, country_codes, uni_ids)
    considered = len(uni_rows)
    notes: list[dict[str, str]] = []
    meta: dict[str, Any] = {"considered": considered, "notes": notes, "home": None}
    if diplomas:
        uni_rows = _diploma_filter(conn, uni_rows, diplomas)
    if not uni_rows:
        return 200, {"engine": "c", "count": 0, "total_matched": 0, "results": [], "meta": meta}

    # ---- location ------------------------------------------------------------------
    home, home_notes = _resolve_home(conn, payload, user)
    notes.extend(home_notes)
    meta["home"] = (
        {k: home[k] for k in ("name", "country", "lat", "lon", "source", "ambiguous")} if home else None
    )
    country_hint = country_codes[0] if len(country_codes) == 1 else (home["country"] if home else None)
    anchors, inside_targets, target_notes = (
        _target_anchors(conn, uni_rows, target_cities, country_hint or None) if target_cities else ([], set(), [])
    )
    notes.extend(target_notes)

    def dist_from(point: tuple[float, float], u: sqlite3.Row) -> Optional[float]:
        if u["lat"] is None or u["lon"] is None:
            return None
        return round(_haversine_km(point[0], point[1], float(u["lat"]), float(u["lon"])), 1)

    home_point = (float(home["lat"]), float(home["lon"])) if home else None
    home_dist: dict[int, float] = {}
    if home_point:
        for u in uni_rows:
            d = dist_from(home_point, u)
            if d is not None:
                home_dist[int(u["id"])] = d

    anchor_dist: dict[int, float] = {}
    if anchors:
        for u in uni_rows:
            uid = int(u["id"])
            if uid in inside_targets:
                anchor_dist[uid] = 0.0
                continue
            ds = [d for d in (dist_from(a, u) for a in anchors) if d is not None]
            if ds:
                anchor_dist[uid] = min(ds)

    # Hard distance bound: home first (that is what "how far from home" asks), else the targets.
    if max_dist is not None:
        bound_source = home_dist if home_point else anchor_dist
        if not home_point and not anchors:
            # A radius was asked for but there is nothing to measure from. Never widen that to
            # all of Europe: keep the student's own country, or return nothing if it is unknown.
            fallback_country = normalize_country(
                payload.get("home_country") or (user.get("home_country") if user else "") or ""
            )
            if fallback_country and not country_codes:
                uni_rows = [u for u in uni_rows if str(u["country_code"] or "").upper() == fallback_country]
                notes.append({"code": "distance_bound_country", "detail": fallback_country})
            elif not country_codes:
                notes.append({"code": "distance_bound_unresolved", "detail": ""})
                return 200, {"engine": "c", "count": 0, "total_matched": 0, "results": [], "meta": meta}
            else:
                notes.append({"code": "distance_bound_country", "detail": ",".join(country_codes)})
            if not uni_rows:
                return 200, {"engine": "c", "count": 0, "total_matched": 0, "results": [], "meta": meta}
        else:
            before = len(uni_rows)
            uni_rows = [u for u in uni_rows if bound_source.get(int(u["id"]), math.inf) <= max_dist]
            if before - len(uni_rows) > 0:
                meta["excluded_by_distance"] = before - len(uni_rows)
            if not uni_rows:
                return 200, {"engine": "c", "count": 0, "total_matched": 0, "results": [], "meta": meta}

    # ---- pseudo-criteria -----------------------------------------------------------
    pseudo_prefs: list[CQueryPref] = []
    pseudo_values: dict[int, dict[int, float]] = {}
    score_dist = anchor_dist if anchors else home_dist
    if score_dist:
        stated = max_dist is not None or bool(anchors)
        _, raw_imp = _first_present(payload, "distance_importance")
        weight = _parse_finite_float(raw_imp)
        if weight is None:
            weight = DEFAULT_LOCATION_WEIGHT_STATED if stated else DEFAULT_LOCATION_WEIGHT
        weight = max(0.0, min(5.0, weight))
        if weight > 0:
            pseudo_values[PSEUDO_LOCATION_ID] = {uid: _location_score(d) for uid, d in score_dist.items()}
            pseudo_prefs.append(
                CQueryPref(PSEUDO_LOCATION_ID, CRIT_TYPE_NUM, 100.0, 0, weight, 1, 0, -1e12, 1e12, 100.0)
            )
    if fields:
        _, raw_fimp = _first_present(payload, "fields_importance")
        fweight = _parse_finite_float(raw_fimp)
        fweight = DEFAULT_FIELD_WEIGHT if fweight is None else max(0.0, min(5.0, fweight))
        if fweight > 0:
            psup = _psup_tokens_by_uni(conn)
            fit_by_uni: dict[int, float] = {}
            for u in uni_rows:
                fit = _best_field_fit(u, fields, psup.get(int(u["id"])))
                if fit is not None:
                    fit_by_uni[int(u["id"])] = fit
            pseudo_values[PSEUDO_FIELD_ID] = fit_by_uni
            # Lookup mode: "schools that teach this field", not just "rank by field"
            min_fit = _parse_finite_float(payload.get("min_field_fit"))
            if min_fit is not None and min_fit > 0:
                uni_rows = [u for u in uni_rows if fit_by_uni.get(int(u["id"]), 0.0) >= min_fit]
                if not uni_rows:
                    return 200, {"engine": "c", "count": 0, "total_matched": 0, "results": [], "meta": meta}
            pseudo_prefs.append(
                CQueryPref(PSEUDO_FIELD_ID, CRIT_TYPE_NUM, 100.0, 0, fweight, 1, 0, -1e12, 1e12, 100.0)
            )

    # ---- dynamic user criteria -----------------------------------------------------
    defs_by_id, defs_by_code, enum_cache = _load_criteria_meta(conn)
    user_prefs = _build_c_prefs(conn, payload, user, defs_by_id, defs_by_code, enum_cache)
    all_prefs = user_prefs + pseudo_prefs
    c_prefs = (CQueryPref * max(1, len(all_prefs)))()
    for i, cp in enumerate(all_prefs):
        c_prefs[i] = cp
    pref_ids = {cp.criterion_id for cp in all_prefs}

    c_unis, _keepalive = _build_c_universities(conn, uni_rows, defs_by_id, enum_cache, pref_ids, pseudo_values)
    c_query = CSearchQuery(
        category_id=-1,  # categories were applied in SQL (supports several at once)
        public_filter=public_filter,
        country_code=b"",  # countries were applied in SQL
        student_grade=student_grade,
        max_budget=max_budget,
        max_results=len(uni_rows),
        num_prefs=len(all_prefs),
        prefs=c_prefs,
        prior_weight=PRIOR_WEIGHT_POINTS,
        realism_weight=REALISM_WEIGHT,
    )
    c_results = (CSearchResult * len(uni_rows))()
    matched = lib.search_universities(c_unis, len(uni_rows), ctypes.byref(c_query), c_results)

    uni_map = {int(u["id"]): u for u in uni_rows}
    results = []
    for i in range(min(matched, limit)):
        res = c_results[i]
        uid = int(res.university_id)
        extras: dict[str, Any] = {}
        if uid in home_dist:
            extras["distance_km"] = home_dist[uid]
        if uid in anchor_dist:
            extras["target_distance_km"] = anchor_dist[uid]
        if PSEUDO_FIELD_ID in pseudo_values and uid in pseudo_values[PSEUDO_FIELD_ID]:
            extras["field_fit"] = round(pseudo_values[PSEUDO_FIELD_ID][uid], 1)
        results.append(_format_result(res, uni_map[uid], lang, extras))
    meta["after_filters"] = len(uni_rows)
    return 200, {"engine": "c", "count": len(results), "total_matched": matched, "results": results, "meta": meta}
