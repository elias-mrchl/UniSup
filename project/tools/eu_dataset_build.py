"""Offline stage of the EU dataset pipeline: filter, classify, de-duplicate, write.

Input : raw OpenAlex (+ optional Wikidata, ETER) downloads cached by build_eu_dataset.py
Output: ``project/data/eu_universities.json.gz``

Everything here is deterministic and network-free so the heuristics can be
re-tuned and the dataset rebuilt in seconds.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from project.server.countries import COUNTRIES, DATASET_COUNTRY_CODES
from project.server.textnorm import fold

# --------------------------------------------------------------------------- name rules
# All patterns are applied to fold()-ed names: lower-case, accents stripped,
# punctuation collapsed to single spaces.

# A name must look like a teaching higher-education institution (any EU language)
# unless Wikidata says so.
_HEI_NAME = re.compile(
    r"\b("
    r"\w*univer\w*|\w*uniwersytet\w*|\w*egyetem\w*|\w*unibertsitate\w*|yliopisto\w*|ulikool\w*|sveuciliste\w*|veleuciliste\w*|"
    r"\w*hochschul\w*|\w*hogeschool\w*|\w*hogskol\w*|hoyskol\w*|\w*korkeakoulu\w*|"
    r"haute ecole|hautes etudes|ecole|ecoles|escola|escuela|scuola|"
    r"akademi\w*|academy|academie|accademia|akademija|"
    r"college|collegium|polytechn\w*|politecni\w*|politehnic\w*|politechnik\w*|"
    r"conservat\w*|konservatori\w*|"
    r"wyzsz\w* szkol\w*|szkola wyzsza|vysok\w* skol\w*|visok\w* skol\w*|visoka sola|foiskola\w*|"
    r"business school|school of|institut\w* (national|polytechni|catholi|d etudes|of technology|universitaire|superieur)|"
    r"institute of technology|technological (educational )?institute|institut national|instituto (politecnico|superior)|istituto universitario|"
    r"erhvervsakademi\w*|ammattikorkeakoulu\w*|yrkeshogskol\w*|"
    r"grande ecole|sciences po|insa|hec|essec|escp|edhec|emlyon|neoma|kedge|skema|audencia|"
    r"bocconi|insead|eth|epfl|tum|kth|ntnu|dtu|tu|ku|haw|oth|esade|oniris|vetagro sup|espci|junia|isep|eurecom|"
    r"centrale|mines|telecom|chimie parist\w*|arts et metiers|institut agro|karolinska|ieseg|institut d economie scientifique"
    r")\b"
)

# Tier 1 - never a student-facing institution, whatever else the name says.
_ALWAYS_EXCLUDE = re.compile(
    r"\b("
    r"gymnasium|gymnazium|gimnazij\w*|kantonsschule|lycee|lyceum|liceo|realschule|gesamtschule|"
    r"primary school|secondary school|high school|kindergarten|school district|"
    r"laboratoire|laboratory|laboratorio|laboratorium|"
    r"hospital|hopital|klinik|klinikum|clinic|ziekenhuis|"
    r"museum|musee|muzeum|museo|bibliotheque|library|bibliothek|"
    r"militair\w*|militar\w*|militaer\w*|military|police|polizei|garda|gendarm\w*|air force|naval|armed forces|defence|defense|war college|"
    r"bundeswehr|army|marine corps|fire service|"
    r"research (institute|centre|center|unit|group|council|network)|(institut|instituto|institute|centre|centro|istituto) (de|of|for|per|voor|fur)? ?(research|recherche|investigac\w*|ricerca|biomedic\w*)|"
    r"continuing education|formation continue|weiterbildung|executive education|bologna center|"
    r"comue|communaut\w*|consorti\w*|alliance|network|netzwerk|association|verband|verein|federation|"
    r"lung (center|centre)|legal medicine|cnous|cooperation universitaire|research and innovation (center|centre)|"
    r"centrum komputerowe|computer cent(re|er)|supercomputing|universities union|research school|graduate school of (neuroscience|physics|astronomy|linguistics|chemistry|biology|mathematics)"
    r")\b"
)
# Tier 2 - legal-form words that also occur in real universities' legal names
# ("Fundacion Universitaria San Pablo CEU"): excluded unless a university anchor is present.
_SOFT_EXCLUDE = re.compile(r"\b(foundation|fondation|stiftung|fundacja|fundacion|fundacao|stichting)\b")
# Entries that START with these are research units / faculties / support structures.
_UNIT_PREFIX = re.compile(
    r"^(centre|center|centro|centrum|cent|research|forschung\w*|institute for|institut fur|institut de recherche|"
    r"unite|unit|department|departement|faculty|faculte|fakultat|fakulteta|facultad|facolta|school of)\b"
)
# "Institut ..." / "Institute ..." names are mostly research units; only these forms are teaching institutions.
_INSTITUTE_PREFIX = re.compile(r"^(institut|institute|instituto|istituto|inst)\b")
_INSTITUTE_OK = re.compile(
    r"\b(national|polytechni\w*|catholi\w*|catolic\w*|d etudes|of technology|universitaire|superieur\w*|agro|politecnico|"
    r"technolog\w*|engineering|ingenieur\w*|ingenier\w*|des sciences|sciences appliquees|telecom|mines)\b"
)
# A genuine university anchor rescues unit-prefixed names ("Centro Universitario ...").
_UNIV_ANCHOR_STEMS = ("univer", "uniwersytet", "hochschul", "hogeschool", "hogskol", "unibertsitate")
_UNIV_WORD_ANCHOR = re.compile(r"\b(?:ecole|academy|conservat\w*|akademi\w*)\b")


def _has_univ_anchor(name_folded: str) -> bool:
    return any(stem in name_folded for stem in _UNIV_ANCHOR_STEMS) or bool(_UNIV_WORD_ANCHOR.search(name_folded))

_PRIVATE_NAME = re.compile(
    r"\b(private|privat\w*|catholic\w*|catholique\w*|katholisch\w*|katolick\w*|katolisk\w*|catolica|cattolica|"
    r"christian\w*|evangelisch\w*|protestant\w*|luther\w*|pontifical|pontificia|"
    r"business school|handelshochschule|escp|essec|edhec|emlyon|neoma|kedge|skema|audencia|"
    r"ie university|esade|bocconi|nyenrode)\b"
)

# --------------------------------------------------------------------------- category rules
_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("engineering_school", re.compile(r"\b(arts et metiers|institut national des sciences appliquees|insa|ecole centrale|centrale|ecole des mines|mines|telecom|espci|chimie parist\w*|imt)\b")),
    ("open_online", re.compile(r"\b(open univer\w*|distance|fernuniv\w*|online|uned|universidade aberta|e learning)\b")),
    ("grande_ecole", re.compile(r"\b(ecole normale superieure|ecole polytechnique|ecole pratique des hautes etudes(?! commerc)|ecole des chartes|college de france|grande ecole)\b")),
    ("law_political", re.compile(r"\b(?:sciences po|institut d etudes politiques|political|politi\w+ science\w*|diplomat\w*)\b")),
    ("law_political", re.compile(r"\b(?:public administration|school of law|faculty of law|jurid\w*|rechts\w*)\b")),
    ("medical_health", re.compile(r"\b(?:medic\w*|medizin\w*|health|gesundheit\w*|pharma\w*|farmac\w*)\b")),
    ("medical_health", re.compile(r"\b(?:nursing|dental|stomatolog\w*|sanit\w*|sante|gezondheid)\b")),
    ("medical_health", re.compile(r"\b(?:karolinska|kinesi\w*|physiotherap\w*|ifsi|infirmier\w*)\b")),
    ("agricultural_vet", re.compile(r"\b(?:agri\w*|agro\w*|veterin\w*|forest\w*|landwirtschaft\w*|life sciences)\b")),
    ("agricultural_vet", re.compile(r"\b(?:natural resources|tierarzt\w*|wageningen|horticult\w*|boku|institut agro)\b")),
    ("sports_staps", re.compile(r"\b(sport\w*|physical education|staps|idrott\w*|gymnastik)\b")),
    ("hospitality_tourism", re.compile(r"\b(hotel\w*|hospitality|touris\w*|culinary|gastronom\w*)\b")),
    ("journalism_media", re.compile(r"\b(journalis\w*|media|communication\w*|audiovis\w*)\b")),
    ("social_work", re.compile(r"\b(social work|sozialarbeit|soziale arbeit|travail social|sociaal werk|efts)\b")),
    ("teacher_education", re.compile(r"\b(?:pedagog\w*|padagog\w*|teacher\w*|inspe|lehrer\w*)\b")),
    ("teacher_education", re.compile(r"\b(?:magisteri\w*|education\w* univer\w*|university of education|institute of education)\b")),
    ("art_conservatory", re.compile(r"\b(conservatoire|conservatori\w*|conservatory|konservatori\w*|music\w*|musik\w*|muzyk\w*|muzic\w*|hudeb\w*|zene\w*|"
                                     r"kunst\w*|arts|fine arts|beaux arts|bellas artes|belle arti|design|film\w*|theatre|theater|drama|dance|danse|architect\w*|academy of art\w*)\b")),
    ("business_school", re.compile(r"\b(business|management|commerc\w*|handels\w*|economic\w*|economi\w*|finance|kaufm\w*|gestion|negocios|wirtschaft\w*|"
                                    r"bocconi|hec|essec|edhec|escp|emlyon|neoma|kedge|skema|audencia|iae|insead|esade|ie university)\b")),
    ("engineering_school", re.compile(r"\b(technical|technische\w*|technolog\w*|technik\w*|techni\w*|engineering|ingenieur\w*|ingenier\w*|ingegner\w*|"
                                       r"polytechn\w*|politecni\w*|politehnic\w*|politechnik\w*|ecole centrale|ecole des mines|mines|telecom|supelec|centrale|insa|arts et metiers|"
                                       r"institut national des sciences appliquees|eth|epfl|tum|kth|dtu)\b")),
    ("applied_sciences", re.compile(r"\b(applied sciences|angewandte|fachhochschul\w*|hogeschool\w*|haute ecole|ammattikorkeakoulu\w*|yrkeshogskol\w*|erhvervsakademi\w*|"
                                     r"university colleges?|institut universitaire de technologie|iut|instituto politecnico|veleuciliste\w*|nauk stosowanych|"
                                     r"scuola universitaria professionale|hochschul\w*|hogskol\w*|hoyskol\w*|foiskola\w*|wyzsz\w* szkol\w*|vysok\w* skol\w*|visok\w* skol\w*)\b")),
]

# Wikidata instance-of labels (English) used when the enrichment stage ran.
_WD_HEI = re.compile(
    r"(university|higher education institution|college|grande [eé]cole|business school|conservatoire|conservatory|academy of|polytechnic|"
    r"institute of technology|engineering school|school of engineering|art school|music school|school of architecture|medical school|"
    r"graduate school|faculty|institut national|[eé]cole)"
)
_WD_NOT_HEI = re.compile(
    r"(secondary school|gymnasium|lyc[eé]e|primary school|research institute|research center|research centre|laboratory|"
    r"community of universities|association|learned society|hospital|library|museum|consortium|foundation|non-profit organization|"
    r"military academy|police academy)"
)
_WD_PRIVATE = re.compile(r"(private|non-profit|not-for-profit|catholic|church|religious)")
_WD_PUBLIC = re.compile(r"(public university|state university|national university|public research university|state school|public institution|"
                        r"public university of|grand [eé]tablissement)")

# --------------------------------------------------------------------------- research-field affinity
APP_FIELDS = ("cs_ai", "engineering", "business", "health", "law", "arts", "humanities", "sciences")

_FIELD_MAP: dict[str, dict[str, float]] = {
    "Computer Science": {"cs_ai": 1.0},
    "Decision Sciences": {"sciences": 0.5, "cs_ai": 0.5},
    "Engineering": {"engineering": 1.0},
    "Chemical Engineering": {"engineering": 1.0},
    "Materials Science": {"engineering": 0.7, "sciences": 0.3},
    "Energy": {"engineering": 1.0},
    "Business, Management and Accounting": {"business": 1.0},
    "Economics, Econometrics and Finance": {"business": 1.0},
    "Medicine": {"health": 1.0},
    "Nursing": {"health": 1.0},
    "Dentistry": {"health": 1.0},
    "Health Professions": {"health": 1.0},
    "Veterinary": {"health": 0.5, "sciences": 0.5},
    "Pharmacology, Toxicology and Pharmaceutics": {"health": 1.0},
    "Neuroscience": {"health": 0.7, "sciences": 0.3},
    "Immunology and Microbiology": {"health": 0.6, "sciences": 0.4},
    "Biochemistry, Genetics and Molecular Biology": {"health": 0.4, "sciences": 0.6},
    "Agricultural and Biological Sciences": {"sciences": 1.0},
    "Environmental Science": {"sciences": 1.0},
    "Earth and Planetary Sciences": {"sciences": 1.0},
    "Physics and Astronomy": {"sciences": 1.0},
    "Chemistry": {"sciences": 1.0},
    "Mathematics": {"sciences": 1.0},
    "Psychology": {"humanities": 1.0},
    "Social Sciences": {"humanities": 1.0},
    "Arts and Humanities": {"humanities": 1.0},
}
# Sub-field keywords override the coarse field (checked in order).
_SUBFIELD_KEYWORDS: list[tuple[str, dict[str, float]]] = [
    ("law", {"law": 1.0}),
    ("political science", {"law": 1.0}),
    ("public administration", {"law": 1.0}),
    ("international relations", {"law": 1.0}),
    ("visual arts", {"arts": 1.0}),
    ("music", {"arts": 1.0}),
    ("architecture", {"arts": 1.0}),
    ("museology", {"arts": 1.0}),
    ("design", {"arts": 1.0}),
    ("sports", {"health": 0.5, "sciences": 0.5}),
    ("artificial intelligence", {"cs_ai": 1.0}),
    ("information systems", {"cs_ai": 1.0}),
    ("software", {"cs_ai": 1.0}),
]


def field_affinity(topics: list[list[Any]]) -> dict[str, float]:
    """Normalised share of an institution's research output per UniSup study field."""
    acc: dict[str, float] = defaultdict(float)
    for field, subfield, value in topics:
        weights: Optional[dict[str, float]] = None
        sub = fold(subfield)
        for kw, w in _SUBFIELD_KEYWORDS:
            if re.search(rf"\b{kw}\b", sub):
                weights = w
                break
        if weights is None:
            weights = _FIELD_MAP.get(field)
        if not weights:
            continue
        for app_field, w in weights.items():
            acc[app_field] += float(value) * w
    total = sum(acc.values())
    if total <= 0:
        return {}
    return {k: round(v / total, 3) for k, v in sorted(acc.items(), key=lambda kv: -kv[1]) if v / total >= 0.02}


# --------------------------------------------------------------------------- classification


def _wd_classes(wd: Optional[dict[str, str]]) -> list[str]:
    if not wd:
        return []
    return [c.strip().lower() for c in (wd.get("classes") or "").split("|") if c.strip()]


def is_teaching_institution(name_folded: str, classes: list[str]) -> bool:
    """True for student-facing higher-education institutions."""
    if _ALWAYS_EXCLUDE.search(name_folded):
        return False
    has_anchor = _has_univ_anchor(name_folded)
    if _INSTITUTE_PREFIX.search(name_folded) and not _INSTITUTE_OK.search(name_folded):
        return False
    if _UNIT_PREFIX.search(name_folded) and not has_anchor:
        return False
    if _SOFT_EXCLUDE.search(name_folded) and not has_anchor:
        return False
    wd_text = " | ".join(classes)
    if classes and _WD_NOT_HEI.search(wd_text) and not _WD_HEI.search(wd_text):
        return False
    if _HEI_NAME.search(name_folded):
        return True
    return bool(classes and _WD_HEI.search(wd_text))


def classify_category(name_folded: str, classes: list[str], is_public: Optional[bool]) -> str:
    for code, pattern in _RULES:
        if pattern.search(name_folded):
            return code
    wd_text = " | ".join(classes)
    if re.search(r"business school", wd_text):
        return "business_school"
    if re.search(r"(engineering school|school of engineering|institute of technology|technical university)", wd_text):
        return "engineering_school"
    if re.search(r"(university of applied sciences)", wd_text):
        return "applied_sciences"
    if re.search(r"(grande [eé]cole)", wd_text):
        return "grande_ecole"
    if re.search(r"(conservatoire|conservatory|art school|music school|school of architecture)", wd_text):
        return "art_conservatory"
    if is_public is None:
        return "general_university"
    return "private_university" if is_public is False else "public_university"


def infer_sector(name_folded: str, classes: list[str], cc: str) -> Optional[bool]:
    """True = public, False = private, None = unknown (treated as public downstream)."""
    wd_text = " | ".join(classes)
    if classes:
        if _WD_PUBLIC.search(wd_text):
            return True
        if _WD_PRIVATE.search(wd_text):
            return False
    if _PRIVATE_NAME.search(name_folded):
        return False
    # Polish "Wyzsza Szkola ..." without "panstwowa" (state) is almost always non-public.
    if cc == "PL" and re.search(r"\bwyzsz\w* szkol\w*", name_folded) and not re.search(r"\bpanstwow\w*|\bpublic\b|\bstate\b", name_folded):
        return False
    return None


def _english_name(rec: dict[str, Any], wd: Optional[dict[str, str]]) -> str:
    if wd and wd.get("label_en"):
        return wd["label_en"].strip()
    return rec["name"]


def _french_name(rec: dict[str, Any], wd: Optional[dict[str, str]], name_en: str) -> str:
    if wd and wd.get("label_fr"):
        return wd["label_fr"].strip()
    if rec["cc"] in ("FR", "LU", "BE") and rec["name"]:
        return rec["name"]
    return name_en


def _year(iso: str) -> Optional[int]:
    m = re.match(r"^(-?\d{3,4})", iso or "")
    return int(m.group(1)) if m else None


def _parse_wd_students(wd: Optional[dict[str, str]]) -> Optional[int]:
    if not wd or not wd.get("students"):
        return None
    try:
        return int(float(wd["students"]))
    except ValueError:
        return None


def _build_single_record(
    rec: dict[str, Any],
    wikidata: dict[str, dict[str, str]],
    field_groups: Optional[dict[str, list[list[Any]]]],
    stats: Counter,
) -> Optional[tuple[bool, dict[str, Any]]]:
    stats["input"] += 1
    if rec.get("status") != "active":
        stats["drop_inactive"] += 1
        return None
    if rec["cc"] not in COUNTRIES or rec.get("lat") is None or rec.get("lon") is None:
        stats["drop_no_geo_or_country"] += 1
        return None
    wd = wikidata.get(rec["wd"]) if rec.get("wd") else None
    if wd and wd.get("dissolved"):
        stats["drop_dissolved"] += 1
        return None
    classes = _wd_classes(wd)
    folded = fold(rec["name"])
    teaching = is_teaching_institution(folded, classes)
    if not teaching:
        stats["drop_not_teaching"] += 1
    is_public = infer_sector(folded, classes, rec["cc"])
    category = classify_category(folded, classes, is_public)
    if category == "private_university" and is_public is None:
        is_public = False
    name_en = _english_name(rec, wd)
    groups = (field_groups or {}).get(rec["oa"])
    built = {
        "id": rec["oa"],
        "ror": rec["ror"],
        "wikidata": rec["wd"],
        "name": rec["name"],
        "name_en": name_en,
        "name_fr": _french_name(rec, wd, name_en),
        "acronyms": rec["acr"],
        "country": rec["cc"],
        "city": rec["city"],
        "region": rec["region"],
        "lat": round(float(rec["lat"]), 5),
        "lon": round(float(rec["lon"]), 5),
        "website": rec["url"],
        "works": rec["works"],
        "cited_by": rec["cites"],
        "students": _parse_wd_students(wd),
        "founded": _year(wd.get("inception", "")) if wd else None,
        "is_public": is_public,
        "sector_known": bool(classes) and (is_public is not None),
        "category": category,
        "fields": field_affinity(groups if groups else rec["topics"]),
    }
    if teaching:
        stats[f"cat_{category}"] += 1
    return teaching, built


def build_records(
    openalex: list[dict[str, Any]],
    wikidata: dict[str, dict[str, str]],
    field_groups: Optional[dict[str, list[list[Any]]]] = None,
) -> tuple[list[dict[str, Any]], Counter, list[dict[str, Any]]]:
    """Teaching institutions, counters, and the records the name filter rejected."""
    stats: Counter = Counter()
    kept: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for rec in openalex:
        built = _build_single_record(rec, wikidata, field_groups, stats)
        if built is not None:
            teaching, item = built
            (kept if teaching else rejected).append(item)
    return kept, stats, rejected


def dedupe(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Collapse records sharing country + folded name (keep the richest one)."""
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for r in records:
        key = (r["country"], fold(r["name_en"]) or fold(r["name"]))
        cur = best.get(key)
        if cur is None or (r["works"], r["students"] or 0) > (cur["works"], cur["students"] or 0):
            best[key] = r
        # also guard the native spelling
    seen_native: dict[tuple[str, str], dict[str, Any]] = {}
    for r in best.values():
        key = (r["country"], fold(r["name"]))
        cur = seen_native.get(key)
        if cur is None or (r["works"], r["students"] or 0) > (cur["works"], cur["students"] or 0):
            seen_native[key] = r
    out = sorted(seen_native.values(), key=lambda r: (r["country"], -r["works"], r["name"]))
    return out, len(records) - len(out)


# --------------------------------------------------------------------------- ETER (official register)
# ETER ships one row per institution and reference year; the latest year wins.
# Codes as documented in the ETER handbook.
_ETER_COUNTRY = {"EL": "GR", "UK": "GB"}
_ETER_COL_COUNTRY = "Country Code"
_ETER_COL_YEAR = "Reference year"
_ETER_MISSING = {"", "m", "a", "x", "xc", "xr", "c", "s", "n", "nc"}
# Legal status: 0 public, 1 private, 2 private but government-dependent (Dutch
# hogescholen, UK universities...). Students pay the statutory fee at the last
# kind, so the app treats it as public - except in Italy (non-state "legally
# recognised" universities) and Slovenia (concession schools), which charge
# private fees.
_ETER_PUBLIC = {"0": True, "1": False, "2": True}
_ETER_DEPENDENT_IS_PRIVATE = {"IT", "SI"}
# ISCED-F broad fields of study -> UniSup study fields.
_ETER_FIELDS: dict[str, dict[str, float]] = {
    "Education": {"humanities": 1.0},
    "Arts and Humanities": {"arts": 0.5, "humanities": 0.5},
    "Social sciences, journalism and information": {"humanities": 1.0},
    "Business, administration and law": {"business": 0.6, "law": 0.4},
    "Natural sciences, mathematics and statistics": {"sciences": 1.0},
    "Information and Communication Technologies": {"cs_ai": 1.0},
    "Engineering, manufacturing and construction": {"engineering": 1.0},
    "Agriculture, forestry, fisheries and veterinary": {"sciences": 1.0},
    "Health and welfare": {"health": 1.0},
    "Services": {"business": 1.0},
}
# Not a place a school leaver applies to.
_ETER_SKIP_CATEGORY = re.compile(r"(vocational|adult|police|military|defen[cs]e)", re.I)
# Merged into another institution since ETER's last data year (2020), and still
# listed as active by OpenAlex: the Greek TEIs (2019 reform), Šiauliai University
# (into Vilnius University, 2021), the Carlow and Waterford institutes of
# technology (into South East Technological University, 2022).
_ETER_GONE_NAME = re.compile(
    r"(τεχνολογικο εκπαιδευτικο ιδρυμα|\bτει\b|siauliu universitetas|institute of technology,? carlow|waterford institute of technology)",
    re.I,
)


def _strip_accents(text: str) -> str:
    """Lower-case without accents, keeping non-Latin letters (fold() drops Greek)."""
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def _eter_num(value: str) -> Optional[float]:
    value = (value or "").strip()
    if value in _ETER_MISSING:
        return None
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def _eter_fields(row: dict[str, str]) -> dict[str, float]:
    acc: dict[str, float] = defaultdict(float)
    for level in ("5", "6", "7"):
        for broad, weights in _ETER_FIELDS.items():
            n = _eter_num(row.get(f"Students enrolled at ISCED {level} - {broad}", ""))
            if not n:
                continue
            for field, w in weights.items():
                acc[field] += n * w
    total = sum(acc.values())
    if total <= 0:
        return {}
    return {k: round(v / total, 3) for k, v in sorted(acc.items(), key=lambda kv: -kv[1]) if v / total >= 0.02}


def _eter_website(url: str) -> str:
    url = (url or "").strip()
    if url in _ETER_MISSING:
        return ""
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    return url


def _eter_str(row: dict[str, str], key: str) -> str:
    val = row.get(key)
    return val.strip() if val else ""


def _eter_students_total(row: dict[str, str]) -> Optional[int]:
    isced57 = _eter_num(row.get("Total students enrolled ISCED 5-7", ""))
    isced8 = _eter_num(row.get("Total students enrolled at ISCED 8", ""))
    parts = [p for p in (isced57, isced8) if p is not None]
    if not parts:
        return None
    total = int(sum(parts))
    return total if total > 0 else None


def _eter_public_flag(cc: str, legal: str) -> Optional[bool]:
    if cc in _ETER_DEPENDENT_IS_PRIVATE and legal == "2":
        return False
    return _ETER_PUBLIC.get(legal)


def _parse_eter_row(row: dict[str, str], last_year: dict[str, str]) -> Optional[dict[str, Any]]:
    cc = _ETER_COUNTRY.get(row[_ETER_COL_COUNTRY], row[_ETER_COL_COUNTRY])
    if cc not in COUNTRIES:
        return None
    founded = _eter_num(row.get("Foundation year", ""))
    ror = _eter_str(row, "ROR ID")
    legal = _eter_str(row, "Legal status")
    valid_founded = int(founded) if founded and 900 < founded < 2100 else None
    return {
        "eter": row["ETER ID"],
        "cc": cc,
        "name": _eter_str(row, "Institution Name"),
        "name_en": _eter_str(row, "English Institution Name"),
        "acr": _eter_str(row, "Institution Acronym"),
        "ror": "" if ror in _ETER_MISSING else ror.rstrip("/").rsplit("/", 1)[-1],
        "city": _eter_str(row, "Name of the city"),
        "lat": _eter_num(row.get("Geographic coordinates - latitude", "")),
        "lon": _eter_num(row.get("Geographic coordinates - longitude", "")),
        "website": _eter_website(row.get("Institutional website", "")),
        "public": _eter_public_flag(cc, legal),
        "applied": _eter_str(row, "Institution Category standardized") == "2",
        "category_en": _eter_str(row, "Institution Category - English"),
        "students": _eter_students_total(row),
        "founded": valid_founded,
        "fields": _eter_fields(row),
        "current": row[_ETER_COL_YEAR] == last_year[row[_ETER_COL_COUNTRY]],
    }


def load_eter(path: Path) -> list[dict[str, Any]]:
    """Latest row per ETER institution in the dataset countries, reduced to what the app uses."""
    if not path.exists():
        return []
    latest: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh, delimiter=";"):
            key = row.get("ETER ID") or ""
            if key and (key not in latest or row[_ETER_COL_YEAR] > latest[key][_ETER_COL_YEAR]):
                latest[key] = row
    last_year: dict[str, str] = defaultdict(str)
    for row in latest.values():
        last_year[row[_ETER_COL_COUNTRY]] = max(last_year[row[_ETER_COL_COUNTRY]], row[_ETER_COL_YEAR])
    return [parsed for row in latest.values() if (parsed := _parse_eter_row(row, last_year)) is not None]


def _eter_category(category: str, eter: dict[str, Any]) -> str:
    if eter["applied"] and category in ("general_university", "public_university", "private_university"):
        return "applied_sciences"
    return category


def _token_overlap(a: frozenset[str], b: frozenset[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


# Words that say what kind of school it is, not which one: two names sharing
# only these ("West London College" / "University College London") are not a match.
_GENERIC_TOKENS = frozenset(
    """
    college colleges school schools academy akademie akademia akademija academia accademia akadeemia akademi
    hochschule fachhochschule hogeschool hogescholen hogskola hogskolen hoyskole institute institut instituto istituto
    conservatorio conservatoire conservatory konservatorium ecole escuela escola scuola higher superior superiore
    superieure superieur wyzsza szkola uczelnia panstwowa zawodowa state national nazionale nacional statale
    technical technische technology technological applied sciences science business management music musica musik
    art arts belle beaux bellas fine medical medicine health polytechnic politecnico w im private priv fh ltd limited
    legalmente riconosciuta faculty studies studi european international catholic katholische kolegija visoka vysoka
    skola sola for fur per di del delle della de des du la le el il i y city
    """.split()
)


def _common_words(a: frozenset[str], b: frozenset[str]) -> set[str]:
    """Shared words, counting compounds: "arteveldehogeschool" contains "artevelde"."""
    out = set(a & b)
    for x in a - b:
        for y in b - a:
            short, long_ = (x, y) if len(x) <= len(y) else (y, x)
            if len(short) >= 6 and long_.startswith(short):
                out.add(short)
    return out


def _distinctive(sig: frozenset[str], city: str) -> frozenset[str]:
    return frozenset(t for t in sig if t not in _GENERIC_TOKENS and t not in fold(city).split())


class _EterMatcher:
    def __init__(
        self,
        records: list[dict[str, Any]],
        rejected: list[dict[str, Any]],
        openalex: list[dict[str, Any]],
        ror_owners: Counter,
    ) -> None:
        from project.server.eu_registry import _haversine_km, _sig

        self._haversine_km = _haversine_km
        self._sig = _sig
        self.ror_owners = ror_owners
        self.alt_by_id = {raw["oa"]: raw.get("alt") or [] for raw in openalex}
        self.by_ror: dict[str, tuple[str, dict[str, Any]]] = {}
        self.by_name: dict[tuple[str, str], list[tuple[str, dict[str, Any]]]] = defaultdict(list)
        self.sigs: dict[str, list[tuple[frozenset[str], str, dict[str, Any]]]] = defaultdict(list)

        for kind, r in [("kept", r) for r in records] + [("rejected", r) for r in rejected]:
            self.index(kind, r)
        for raw in openalex:
            if raw.get("status") != "active" and raw.get("cc") in COUNTRIES:
                self.index("gone", {
                    "ror": raw.get("ror") or "", "name": raw["name"], "name_en": raw["name"], "alt": raw.get("alt") or [],
                    "country": raw["cc"], "city": raw.get("city") or "", "lat": raw.get("lat"), "lon": raw.get("lon"),
                })

    def names_of(self, r: dict[str, Any]) -> list[str]:
        return [n for n in {r["name"], r["name_en"], *(r.get("alt") or self.alt_by_id.get(r.get("id", ""), []))} if n]

    def index(self, kind: str, r: dict[str, Any]) -> None:
        if r.get("ror"):
            self.by_ror.setdefault(r["ror"], (kind, r))
        for n in self.names_of(r):
            if len(key := fold(n)) < 4:
                continue
            self.by_name[(r["country"], key)].append((kind, r))
            if (sig := _distinctive(self._sig(n), r.get("city") or "")):
                self.sigs[r["country"]].append((sig, kind, r))

    def near(self, e: dict[str, Any], r: dict[str, Any], km: float) -> bool:
        if fold(e["city"]) and fold(e["city"]) == fold(r.get("city") or ""):
            return True
        if e["lat"] is None or r.get("lat") is None:
            return False
        return self._haversine_km(e["lat"], e["lon"], r["lat"], r["lon"]) <= km

    def overlap(self, e: dict[str, Any], names: list[str], city: str) -> float:
        mine = [d for d in (_distinctive(self._sig(e["name"]), e["city"]), _distinctive(self._sig(e["name_en"]), e["city"])) if d]
        theirs = [d for d in (_distinctive(self._sig(n), city) for n in names) if d]
        best = 0.0
        for m in mine:
            for t in theirs:
                common = _common_words(m, t)
                if any(len(tok) >= 4 for tok in common):
                    score = len(common) / (len(m) + len(t) - len(common))
                    best = max(best, score, 0.5 if sum(len(tok) >= 4 for tok in common) >= 2 else 0.0)
        return best

    def similarity(self, e: dict[str, Any], r: dict[str, Any]) -> float:
        mine = [fold(e["name"]), fold(e["name_en"])]
        best = 0.0
        for n in self.names_of(r):
            if fold(n) in mine:
                return 1.0
            for m in (self._sig(e["name"]), self._sig(e["name_en"])):
                best = max(best, _token_overlap(m, self._sig(n)))
        return best

    def ror_plausible(self, e: dict[str, Any], r: dict[str, Any]) -> bool:
        if math.isclose(self.similarity(e, r), 1.0) or self.overlap(e, self.names_of(r), r.get("city") or "") > 0:
            return True
        mine = _distinctive(self._sig(e["name"]), e["city"]) or _distinctive(self._sig(e["name_en"]), e["city"])
        theirs = any(_distinctive(self._sig(n), r.get("city") or "") for n in self.names_of(r))
        return not (mine and theirs)

    def _lookup_exact_name(self, e: dict[str, Any]) -> Optional[tuple[int, float, tuple[str, dict[str, Any]]]]:
        for n in (e["name"], e["name_en"]):
            fn = fold(n)
            if len(fn) < 4:
                continue
            for kind, r in self.by_name.get((e["cc"], fn), []):
                if self.near(e, r, 50.0):
                    return 2, 1.0, (kind, r)
        return None

    def _lookup_overlap(self, e: dict[str, Any]) -> Optional[tuple[int, float, tuple[str, dict[str, Any]]]]:
        best: Optional[tuple[float, tuple[str, dict[str, Any]]]] = None
        seen: set[int] = set()
        for _sig_unused, kind, r in self.sigs[e["cc"]]:
            if id(r) in seen or not self.near(e, r, 25.0):
                continue
            seen.add(id(r))
            score = self.overlap(e, self.names_of(r), r.get("city") or "")
            if score >= 0.5 and (best is None or score > best[0]):
                best = (score, (kind, r))
        return (1, best[0], best[1]) if best else None

    def lookup(self, e: dict[str, Any]) -> tuple[int, float, Optional[tuple[str, dict[str, Any]]]]:
        if e["ror"] and e["ror"] in self.by_ror and self.ror_owners[e["ror"]] <= 1:
            return 3, self.similarity(e, self.by_ror[e["ror"]][1]), self.by_ror[e["ror"]]
        if (exact := self._lookup_exact_name(e)) is not None:
            return exact
        if e["ror"] and e["ror"] in self.by_ror:
            kind, r = self.by_ror[e["ror"]]
            if kind == "gone" or self.ror_plausible(e, r):
                return 2, self.similarity(e, r), (kind, r)
        return self._lookup_overlap(e) or (0, 0.0, None)


def _enrich_kept_with_eter(rec: dict[str, Any], e: dict[str, Any]) -> None:
    rec["eter"] = e["eter"]
    if e["public"] is not None:
        rec["is_public"] = e["public"]
        rec["sector_known"] = True
    rec["students"] = e["students"] or rec.get("students")
    rec["founded"] = rec.get("founded") or e["founded"]
    rec["category"] = _eter_category(rec["category"], e)
    if not rec.get("fields") and e["fields"]:
        rec["fields"] = e["fields"]
        rec["fields_basis"] = "students"
    if not rec.get("website"):
        rec["website"] = e["website"]


def _build_eter_only_record(e: dict[str, Any], stats: Counter) -> Optional[dict[str, Any]]:
    name = e["name"] or e["name_en"]
    folded = fold(name) + " " + fold(e["name_en"])
    if not e["current"]:
        stats["eter_skip_not_current"] += 1
        return None
    if e["lat"] is None or e["lon"] is None or not e["city"] or not name:
        stats["eter_skip_no_geo"] += 1
        return None
    if _ETER_SKIP_CATEGORY.search(e["category_en"]) or _ALWAYS_EXCLUDE.search(folded):
        stats["eter_skip_not_for_students"] += 1
        return None
    if e["cc"] == "FR":
        stats["eter_skip_fr"] += 1
        return None
    if _ETER_GONE_NAME.search(_strip_accents(f"{e['name']} {e['name_en']}")):
        stats["eter_skip_merged_or_closed"] += 1
        return None
    name_en = e["name_en"] or name
    return {
        "id": f"ETER-{e['eter']}",
        "eter": e["eter"],
        "ror": e["ror"],
        "wikidata": "",
        "name": name,
        "name_en": name_en,
        "name_fr": name if e["cc"] in ("FR", "LU", "BE") else name_en,
        "acronyms": [e["acr"]] if e["acr"] and e["acr"] not in _ETER_MISSING else [],
        "country": e["cc"],
        "city": e["city"],
        "region": "",
        "lat": round(float(e["lat"]), 5),
        "lon": round(float(e["lon"]), 5),
        "website": e["website"],
        "works": 0,
        "cited_by": 0,
        "students": e["students"],
        "founded": e["founded"],
        "is_public": e["public"],
        "sector_known": e["public"] is not None,
        "category": _eter_category(classify_category(folded, [], e["public"]), e),
        "fields": e["fields"],
        "fields_basis": "students",
    }


def _rescue_rejected_record(
    e: dict[str, Any],
    rec: dict[str, Any],
    records: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    stats: Counter,
) -> bool:
    if rec.get("eter"):
        return True
    if not e["current"] or e["cc"] == "FR" or _ALWAYS_EXCLUDE.search(fold(rec["name"])):
        stats["eter_skip_rejected"] += 1
        return False
    rejected.remove(rec)
    records.append(rec)
    stats["eter_rescued_openalex"] += 1
    return True


def _handle_kept_eter_hit(
    matcher: _EterMatcher,
    rec: dict[str, Any],
    e: dict[str, Any],
    stats: Counter,
    log: Optional[list[tuple[dict[str, Any], dict[str, Any]]]],
) -> bool:
    if not rec.get("eter"):
        _enrich_kept_with_eter(rec, e)
        stats["eter_matched"] += 1
        return True
    same_name = any(fold(n) in (fold(e["name"]), fold(e["name_en"])) for n in matcher.names_of(rec))
    if same_name or not e["current"]:
        stats["eter_duplicate_row"] += 1
        if log is not None:
            log.append((e, rec))
        return True
    return False


def _apply_single_eter_hit(
    matcher: _EterMatcher,
    hit: Optional[tuple[str, dict[str, Any]]],
    e: dict[str, Any],
    records: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    stats: Counter,
    log: Optional[list[tuple[dict[str, Any], dict[str, Any]]]],
) -> None:
    kind, rec = hit if hit else ("new", None)
    if kind == "gone":
        stats["eter_skip_merged_or_closed"] += 1
        return
    if kind == "rejected" and rec is not None:
        if not _rescue_rejected_record(e, rec, records, rejected, stats):
            return
        kind = "kept"
    if kind == "kept" and rec is not None and _handle_kept_eter_hit(matcher, rec, e, stats, log):
        return
    new_rec = _build_eter_only_record(e, stats)
    if new_rec is not None:
        records.append(new_rec)
        matcher.index("kept", new_rec)
        stats["eter_added"] += 1


def apply_eter(
    records: list[dict[str, Any]],
    eter: list[dict[str, Any]],
    rejected: list[dict[str, Any]],
    openalex: list[dict[str, Any]],
    log: Optional[list[tuple[dict[str, Any], dict[str, Any]]]] = None,
) -> Counter:
    """Enrich OpenAlex records with ETER and append the institutions OpenAlex lacks.

    Each ETER row is looked up among *all* OpenAlex entries of its country:
    a kept record is enriched; one the name filter ``rejected`` comes back,
    since the official register proves it teaches; an inactive one means the
    institution has merged or closed since ETER's data year, so the row is
    dropped. Only rows with no counterpart at all are added as new institutions.
    """
    stats: Counter = Counter()
    ror_owners = Counter(e["ror"] for e in eter if e["ror"] and e["current"])
    matcher = _EterMatcher(records, rejected, openalex, ror_owners)
    looked = sorted(((matcher.lookup(e), i, e) for i, e in enumerate(eter)), key=lambda t: (-t[0][0], -t[0][1], t[1]))
    for (_strength, _likeness, hit), _i, e in looked:
        _apply_single_eter_hit(matcher, hit, e, records, rejected, stats, log)
    return stats


# In the UK, "academy" and "college" mostly mean secondary schools and
# further-education colleges. Keep the official higher-education providers
# (ETER) and the universities.
_GB_COMMA_CAMPUS = re.compile(r",.*\bcampus\b")
_GB_END_CAMPUS = re.compile(r"\bcampus\s*$")


def keep_gb(rec: dict[str, Any]) -> bool:
    if rec["country"] != "GB":
        return True
    name = fold(rec["name_en"]) or fold(rec["name"])
    if _GB_COMMA_CAMPUS.search(name) or _GB_END_CAMPUS.search(name):
        return False
    return bool(rec.get("eter")) or bool(re.search(r"\bunivers\w*", name))


def build(raw_dir: Path, out_path: Path) -> dict[str, Any]:
    from project.tools.build_eu_dataset import load_field_groups, load_openalex, load_wikidata

    openalex = load_openalex(raw_dir)
    wikidata = load_wikidata(raw_dir)
    field_groups = load_field_groups(raw_dir)
    if not openalex:
        raise SystemExit("no OpenAlex data found - run the fetch-openalex stage first")
    # The works-based field mix takes ~20 min of OpenAlex requests (fetch-fields):
    # when the cache is partial, keep the mix the previous build computed.
    previous_fields: dict[str, dict[str, float]] = {}
    if out_path.exists():
        with gzip.open(out_path, "rt", encoding="utf-8") as fh:
            for r in json.load(fh).get("institutions", []):
                if r.get("fields") and r.get("fields_basis", "research") == "research":
                    previous_fields[r["id"]] = r["fields"]
    records, stats, rejected = build_records(openalex, wikidata, field_groups)
    for r in records + rejected:
        if r["id"] not in field_groups and r["id"] in previous_fields:
            r["fields"] = previous_fields[r["id"]]
            stats["field_mix_from_previous_build"] += 1
    eter = load_eter(raw_dir / "eter" / "eter.csv")
    if eter:
        stats.update(apply_eter(records, eter, rejected, openalex))
    before = len(records)
    records = [r for r in records if keep_gb(r)]
    stats["drop_gb_not_higher_education"] = before - len(records)
    records, dupes = dedupe(records)
    stats["dedup_removed"] = dupes
    stats["output"] = len(records)
    stats["wikidata_entities"] = len(wikidata)
    stats["field_mix_from_works"] = sum(1 for r in records if r["id"] in field_groups)

    payload = {
        "version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "countries": list(DATASET_COUNTRY_CODES),
        "sources": [
            {"name": "OpenAlex", "url": "https://openalex.org", "license": "CC0 1.0",
             "used_for": "names, city/region, coordinates, website, research output, research-field mix"},
            {"name": "Wikidata", "url": "https://www.wikidata.org", "license": "CC0 1.0",
             "used_for": "instance-of classes, student counts, founding year, French labels (optional enrichment)"},
        ] + ([
            {"name": "ETER - European Tertiary Education Register", "url": "https://zenodo.org/records/7871040",
             "license": "CC BY 4.0",
             "used_for": "official list of institutions, public/private status, student numbers, fields studied"},
        ] if eter else []),
        "count": len(records),
        "institutions": records,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, "wt", encoding="utf-8", compresslevel=9) as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {out_path} ({out_path.stat().st_size / 1024:.0f} KiB, {len(records)} institutions)")
    for key, val in sorted(stats.items()):
        print(f"  {key:28s} {val}")
    per_country = Counter(r["country"] for r in records)
    print("  per country:", ", ".join(f"{cc}={per_country.get(cc, 0)}" for cc in DATASET_COUNTRY_CODES))
    return payload
