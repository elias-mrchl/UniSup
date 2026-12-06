"""Loader for the EU higher-education register shipped in ``project/data``.

``project/data/eu_universities.json.gz`` is produced by
``project/tools/build_eu_dataset.py`` from open data (OpenAlex and Wikidata,
CC0; ETER, the official European Tertiary Education Register, CC BY 4.0). This
module upserts it into the ``universities`` table:

* rows that already exist (curated demo universities, Parcoursup institutions)
  are matched by country + geography + significant name tokens and only
  *enriched* (coordinates, region, ids, research profile) - never overwritten;
* every other institution is inserted with ``source = 'eu_register'``.

The register publishes no admission statistics, tuition or sector for most
institutions, so those fields are flagged (``has_admission_data = 0``,
``tuition_is_estimate = 1``, ``sector_known``) and the search engine treats them
as *unknown* instead of inventing a number.
"""

from __future__ import annotations

import gzip
import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Optional

from . import config
from .countries import PUBLIC_TUITION_EUR, country_name
from .textnorm import fold, tokens

DATASET_PATH = config.DATA_DIR / "eu_universities.json.gz"
SOURCE_EU = "eu_register"

# Words that carry no identity when comparing institution names across languages.
_STOP_TOKENS = frozenset(
    """
    university universite universitat universidad universidade universita universiteit universitet uniwersytet
    univerzita universitatea universitas of the de la le les du des di del della der van von und et and e y a
    in am an d l et en do da dos das
    """.split()
)
_MATCH_RADIUS_KM = 25.0

_FIELD_LABELS = {
    "cs_ai": ("computer science & AI", "informatique & IA"),
    "engineering": ("engineering", "ingénierie"),
    "business": ("business & economics", "commerce & économie"),
    "health": ("health & life sciences", "santé & sciences du vivant"),
    "law": ("law & political science", "droit & sciences politiques"),
    "arts": ("arts & design", "arts & design"),
    "humanities": ("humanities & social sciences", "lettres & sciences humaines"),
    "sciences": ("natural sciences", "sciences"),
}

_PRIVATE_BASE_TUITION = {
    "business_school": 9000.0,
    "medical_health": 8000.0,
    "engineering_school": 6000.0,
}
_PRIVATE_DEFAULT_TUITION = 5000.0


def load_dataset(path: Optional[Path] = None) -> Optional[dict[str, Any]]:
    """Read the shipped register, or None when it is not installed."""
    target = Path(path) if path else DATASET_PATH
    if not target.is_file():
        return None
    with gzip.open(target, "rt", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else None


def estimate_tuition(country: str, category: str, is_public: bool) -> float:
    """Indicative annual tuition (EUR) when an institution publishes none."""
    public_fee = float(PUBLIC_TUITION_EUR.get(country, 1000.0))
    if is_public:
        return public_fee
    # A private school is never cheaper than the public fee (UK: ~20,000 EUR).
    return max(public_fee, _PRIVATE_BASE_TUITION.get(category, _PRIVATE_DEFAULT_TUITION))


def research_prior(works: Optional[int]) -> float:
    """0-100 log-scaled research-output prior (10 papers -> 0, ~200k papers -> 100)."""
    if not works or works <= 0:
        return 0.0
    return max(0.0, min(100.0, (math.log10(works + 1) - 1.0) / 4.3 * 100.0))


def search_text_for(*parts: object) -> str:
    return " ".join(p for p in (fold(x) for x in parts) if p)


def _sig(name: str) -> frozenset[str]:
    return frozenset(t for t in tokens(name) if t not in _STOP_TOKENS)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(a)))


def _names_match(a: frozenset[str], b: frozenset[str]) -> bool:
    if not a or not b:
        return False
    if a == b:
        return True
    small, big = (a, b) if len(a) <= len(b) else (b, a)
    return len(small) >= 2 and small <= big


class _ExistingIndex:
    """Token index over rows already in ``universities`` for cross-source matching."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.rows: dict[int, dict[str, Any]] = {}
        self.by_token: dict[tuple[str, str], set[int]] = {}
        self.by_external: dict[str, int] = {}
        self.by_slug: dict[str, int] = {}
        for r in conn.execute(
            "SELECT id, slug, country_code, city, name_en, name_fr, lat, lon, external_id, source FROM universities"
        ).fetchall():
            self.add(dict(r))

    def add(self, r: dict[str, Any]) -> None:
        uid = int(r["id"])
        cc = (r["country_code"] or "").upper()
        r["_cc"] = cc
        r["_city"] = fold(r["city"])
        r["_sigs"] = [s for s in (_sig(r["name_en"]), _sig(r["name_fr"])) if s]
        self.rows[uid] = r
        self.by_slug[r["slug"]] = uid
        if r.get("external_id"):
            self.by_external[r["external_id"]] = uid
        for s in r["_sigs"]:
            for t in s:
                self.by_token.setdefault((cc, t), set()).add(uid)

    @staticmethod
    def _collect_signatures(inst: dict[str, Any]) -> list[tuple[str, ...]]:
        sigs = [s for s in (_sig(inst["name"]), _sig(inst.get("name_en", "")), _sig(inst.get("name_fr", ""))) if s]
        if not sigs:
            return []
        # "INSA" + "Lyon" identifies the same school as the curated "INSA Lyon".
        for acr in inst.get("acronyms") or []:
            acr_sig = _sig(f"{acr} {inst['city']}")
            if len(acr_sig) >= 2:
                sigs.append(acr_sig)
        return sigs

    @staticmethod
    def _candidate_distance(
        inst: dict[str, Any], row: dict[str, Any], sigs: list[tuple[str, ...]], city: str
    ) -> Optional[float]:
        ext = inst["id"]
        if not inst.get("_foreign") and row["source"] == SOURCE_EU and row.get("external_id") not in ("", None, ext):
            return None  # already bound to a different register entry
        if not any(_names_match(a, b) for a in sigs for b in row["_sigs"]):
            return None
        if row["lat"] is not None and row["lon"] is not None and inst.get("lat") is not None and inst.get("lon") is not None:
            dist = _haversine_km(inst["lat"], inst["lon"], row["lat"], row["lon"])
            return None if dist > _MATCH_RADIUS_KM and row["_city"] != city else dist
        if row["_city"] == city:
            return 0.0
        if any(a == b and len(a) >= 3 for a in sigs for b in row["_sigs"]):
            # No coordinates to compare (curated row) and the town differs - e.g. the
            # curated "Lyon" vs the register's "Villeurbanne" - but the names are identical.
            return _MATCH_RADIUS_KM
        return None

    def find(self, inst: dict[str, Any]) -> Optional[int]:
        ext = inst["id"]
        if ext in self.by_external:
            return self.by_external[ext]
        slug = f"eu-{ext.lower()}"
        if slug in self.by_slug:
            return self.by_slug[slug]
        sigs = self._collect_signatures(inst)
        if not sigs:
            return None
        cc = inst["country"]
        candidates: set[int] = set()
        for s in sigs:
            for t in s:
                candidates |= self.by_token.get((cc, t), set())
        city = fold(inst["city"])
        best: Optional[tuple[float, int]] = None
        for uid in candidates:
            dist = self._candidate_distance(inst, self.rows[uid], sigs, city)
            if dist is not None and (best is None or dist < best[0]):
                best = (dist, uid)
        return best[1] if best else None


def _summaries(inst: dict[str, Any], cat_names: tuple[str, str]) -> tuple[str, str]:
    cc, city = inst["country"], inst["city"]
    top = [f for f, share in (inst.get("fields") or {}).items() if f in _FIELD_LABELS and share >= 0.12][:3]
    en_fields = ", ".join(_FIELD_LABELS[f][0] for f in top)
    fr_fields = ", ".join(_FIELD_LABELS[f][1] for f in top)
    en = f"{cat_names[0]} in {city}, {country_name(cc, 'en')}."
    fr = f"{cat_names[1]} à {city}, {country_name(cc, 'fr')}."
    if en_fields and inst.get("fields_basis") == "students":
        # From ETER enrolment figures: what students there actually study.
        en += f" Most students study {en_fields}."
        fr += f" La plupart des étudiants y suivent : {fr_fields}."
    elif en_fields:
        en += f" Main research fields: {en_fields}."
        fr += f" Principaux domaines de recherche : {fr_fields}."
    if inst.get("students"):
        en += f" About {inst['students']:,} students.".replace(",", " ")
        fr += f" Environ {inst['students']:,} étudiants.".replace(",", " ")
    return en, fr


def _insert_eu_university(
    conn: sqlite3.Connection,
    index: _ExistingIndex,
    inst: dict[str, Any],
    cat_meta: tuple[int, str, str],
    shared: tuple[Any, ...],
    search_text: str,
) -> None:
    cat_id, cat_en, cat_fr = cat_meta
    is_public_known = inst.get("is_public") is not None
    is_public = 1 if inst.get("is_public") in (True, None) else 0
    summary_en, summary_fr = _summaries(inst, (cat_en, cat_fr))
    tuition = estimate_tuition(inst["country"], inst["category"], bool(is_public))
    cur = conn.execute(
        """
        INSERT INTO universities
            (slug, name_en, name_fr, country_code, city, category_id, is_public,
             acceptance_rate, min_grade, tuition_annual_eur, website, summary_en, summary_fr,
             region, lat, lon, external_id, ror_id, wikidata_id, students, research_works,
             field_profile_json, source, has_admission_data, tuition_is_estimate, sector_known,
             city_norm, search_text)
        VALUES (?, ?, ?, ?, ?, ?, ?, 50.0, 10.0, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?, ?)
        """,
        (
            f"eu-{inst['id'].lower()}",
            inst.get("name_en") or inst["name"],
            inst.get("name_fr") or inst.get("name_en") or inst["name"],
            inst["country"],
            inst["city"],
            cat_id,
            is_public,
            tuition,
            inst.get("website") or "",
            summary_en,
            summary_fr,
            *shared,
            SOURCE_EU,
            1 if is_public_known else 0,
            fold(inst["city"]),
            search_text,
        ),
    )
    index.add(
        {
            "id": int(cur.lastrowid), "slug": f"eu-{inst['id'].lower()}", "country_code": inst["country"], "city": inst["city"],
            "name_en": inst.get("name_en") or inst["name"], "name_fr": inst.get("name_fr") or "",
            "lat": inst["lat"], "lon": inst["lon"], "external_id": inst["id"], "source": SOURCE_EU,
        }
    )


def _update_or_enrich_eu_university(
    conn: sqlite3.Connection,
    index: _ExistingIndex,
    uid: int,
    inst: dict[str, Any],
    cat_meta: tuple[int, str, str],
    shared: tuple[Any, ...],
    search_text: str,
) -> str:
    row = index.rows[uid]
    cat_id, cat_en, cat_fr = cat_meta
    if row["source"] == SOURCE_EU:
        is_public_known = inst.get("is_public") is not None
        is_public = 1 if inst.get("is_public") in (True, None) else 0
        summary_en, summary_fr = _summaries(inst, (cat_en, cat_fr))
        conn.execute(
            """
            UPDATE universities SET
                name_en = ?, name_fr = ?, city = ?, category_id = ?, is_public = ?, sector_known = ?,
                website = ?, summary_en = ?, summary_fr = ?,
                region = ?, lat = ?, lon = ?, external_id = ?, ror_id = ?, wikidata_id = ?,
                students = ?, research_works = ?, field_profile_json = ?, city_norm = ?, search_text = ?
            WHERE id = ?
            """,
            (
                inst.get("name_en") or inst["name"],
                inst.get("name_fr") or inst.get("name_en") or inst["name"],
                inst["city"], cat_id, is_public, 1 if is_public_known else 0,
                inst.get("website") or "", summary_en, summary_fr,
                *shared, fold(inst["city"]), search_text, uid,
            ),
        )
        return "updated"
    conn.execute(
        """
        UPDATE universities SET
            region = CASE WHEN region = '' THEN ? ELSE region END,
            lat = COALESCE(lat, ?), lon = COALESCE(lon, ?),
            external_id = ?, ror_id = ?, wikidata_id = ?,
            students = COALESCE(students, ?), research_works = COALESCE(research_works, ?),
            field_profile_json = CASE WHEN field_profile_json IN ('', '{}') THEN ? ELSE field_profile_json END,
            website = CASE WHEN website = '' THEN ? ELSE website END,
            search_text = ?, city_norm = ?
        WHERE id = ?
        """,
        (
            *shared[:9],
            inst.get("website") or "",
            search_text + " " + row["_city"], row["_city"], uid,
        ),
    )
    row["external_id"] = inst["id"]
    index.by_external[inst["id"]] = uid
    return "enriched"


def import_eu_universities(
    conn: sqlite3.Connection,
    dataset: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Idempotently upsert the EU register. Returns counters for logging/tests."""
    data = dataset if dataset is not None else load_dataset()
    if not data or not data.get("institutions"):
        return {"inserted": 0, "enriched": 0, "updated": 0, "skipped": True}

    cats = {
        r["code"]: (int(r["id"]), r["name_en"], r["name_fr"])
        for r in conn.execute("SELECT id, code, name_en, name_fr FROM university_categories").fetchall()
    }
    default_cat = cats.get("general_university") or cats.get("public_university") or next(iter(cats.values()))
    index = _ExistingIndex(conn)
    counts = {"inserted": 0, "enriched": 0, "updated": 0}

    for inst in data["institutions"]:
        uid = index.find(inst)
        cat_meta = cats.get(inst["category"], default_cat)
        profile = json.dumps(inst.get("fields") or {}, ensure_ascii=False, separators=(",", ":"))
        search_text = search_text_for(
            inst["name"], inst.get("name_en"), inst.get("name_fr"), " ".join(inst.get("acronyms") or []),
            inst["city"], inst.get("region"),
        )
        shared = (
            inst.get("region") or "",
            inst["lat"],
            inst["lon"],
            inst["id"],
            inst.get("ror") or "",
            inst.get("wikidata") or "",
            inst.get("students"),
            inst.get("works"),
            profile,
        )
        if uid is None:
            _insert_eu_university(conn, index, inst, cat_meta, shared, search_text)
            counts["inserted"] += 1
        else:
            kind = _update_or_enrich_eu_university(conn, index, uid, inst, cat_meta, shared, search_text)
            counts[kind] += 1
    return {**counts, "skipped": False}


def refresh_search_columns(conn: sqlite3.Connection) -> int:
    """Fill ``city_norm`` / ``search_text`` for rows created before those columns existed."""
    rows = conn.execute(
        "SELECT id, name_en, name_fr, city, region FROM universities WHERE search_text = '' OR city_norm = ''"
    ).fetchall()
    if not rows:
        return 0
    conn.executemany(
        "UPDATE universities SET city_norm = ?, search_text = ? WHERE id = ?",
        [
            (fold(r["city"]), search_text_for(r["name_en"], r["name_fr"], r["city"], r["region"]), r["id"])
            for r in rows
        ],
    )
    return len(rows)


# A school placed this far from every one of its own Parcoursup programmes was
# geocoded to the wrong town of the same name (Saint-Denis, La Reunion -> Saint-Denis
# near Paris; IUT Saint-Nazaire -> Saint-Nazaire in the Gard).
_PSUP_MISPLACED_KM = 30.0


def _parcoursup_spots_by_uni(conn: sqlite3.Connection) -> dict[int, list[tuple[str, float, float]]]:
    try:
        progs = conn.execute(
            """
            SELECT university_id, city, lat, lon, session FROM parcoursup_formations
            WHERE university_id IS NOT NULL AND lat IS NOT NULL AND lon IS NOT NULL
            """
        ).fetchall()
    except sqlite3.OperationalError:  # no Parcoursup table yet
        return {}
    latest: dict[int, str] = {}
    for p in progs:
        uid = int(p[0])
        latest[uid] = max(latest.get(uid, ""), str(p[4] or ""))
    by_uni: dict[int, list[tuple[str, float, float]]] = {}
    for uid_raw, city, lat, lon, session in progs:
        uid = int(uid_raw)
        if str(session or "") == latest[uid] and -90 <= float(lat) <= 90 and -180 <= float(lon) <= 180:
            by_uni.setdefault(uid, []).append((fold(city), float(lat), float(lon)))
    return by_uni


def _best_parcoursup_coords(
    row: sqlite3.Row, spots: list[tuple[str, float, float]]
) -> Optional[tuple[float, float]]:
    if row[2] is not None and row[3] is not None:
        if any(_haversine_km(float(row[2]), float(row[3]), la, lo) <= _PSUP_MISPLACED_KM for _, la, lo in spots):
            return None  # already where its programmes are
    own_town = fold(row[1])
    same_town = [sp for sp in spots if own_town and (sp[0] == own_town or sp[0].startswith(own_town + " "))]
    counts: dict[tuple[float, float], int] = {}
    for _, la, lo in (same_town or spots):
        key = (round(la, 4), round(lo, 4))
        counts[key] = counts.get(key, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0]


def coordinates_from_parcoursup(conn: sqlite3.Connection) -> int:
    """Place schools where Parcoursup says their programmes are taught.

    Fills schools without coordinates and moves the ones that sit far from all of
    their own programmes. Among a school's programme locations, one in the school's
    own town wins, else the most common one. Returns the number of rows changed.
    """
    by_uni = _parcoursup_spots_by_uni(conn)
    if not by_uni:
        return 0

    changed = 0
    for row in conn.execute("SELECT id, city, lat, lon FROM universities").fetchall():
        spots = by_uni.get(int(row[0]))
        coords = _best_parcoursup_coords(row, spots) if spots else None
        if coords is not None:
            conn.execute("UPDATE universities SET lat = ?, lon = ? WHERE id = ?", (coords[0], coords[1], row[0]))
            changed += 1
    return changed


def geocode_missing_coordinates(conn: sqlite3.Connection) -> int:
    """Give every university without coordinates the position of its town (gazetteer lookup).

    Curated rows and Parcoursup institutions only know their city name; distance
    ranking needs real coordinates. Unresolvable towns stay NULL - the search
    engine then treats their distance as unknown rather than guessing.
    """
    from . import places  # local import: places is only needed here

    # Parcoursup knows where its programmes are taught: better than a town-name lookup.
    done = coordinates_from_parcoursup(conn)
    rows = conn.execute(
        "SELECT id, city, country_code FROM universities WHERE lat IS NULL OR lon IS NULL"
    ).fetchall()
    cache: dict[tuple[str, str], Optional[tuple[float, float]]] = {}
    for r in rows:
        key = (str(r["country_code"] or "").upper(), fold(r["city"]))
        if key not in cache:
            hit = places.resolve_home(conn, r["city"], r["country_code"]) if key[1] else None
            cache[key] = (float(hit["lat"]), float(hit["lon"])) if hit else None  # type: ignore[arg-type]
        coords = cache[key]
        if coords is not None:
            conn.execute("UPDATE universities SET lat = ?, lon = ? WHERE id = ?", (coords[0], coords[1], r["id"]))
            done += 1
    return done
