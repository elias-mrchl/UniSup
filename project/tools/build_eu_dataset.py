#!/usr/bin/env python3
"""Download and build the UniSup EU higher-education dataset.

Pipeline (each stage is independent and resumable):

    fetch-openalex   OpenAlex /institutions (CC0): name, city, region, lat/lon,
                     website, research output and research-field distribution
                     for every EU27 + EFTA institution of type "education".
    fetch-places     GeoNames-derived city list (CC BY 4.0) used to resolve the
                     student's home town (most towns have no university).
    fetch-eter       ETER, the European Tertiary Education Register (CC BY 4.0):
                     the official list of higher-education institutions sent
                     in by national statistics offices. Adds the schools
                     OpenAlex misses or mislabels, and gives public/private
                     status, student numbers and the fields students study.
    fetch-fields     OPTIONAL: unbiased study-field mix per institution (OpenAlex
                     works grouped by sub-field). The ``topic_share`` field used
                     as a fallback only lists an institution's top 25 topics and
                     over-represents the humanities.
    fetch-wikidata   OPTIONAL enrichment (CC0) for the Wikidata ids found above:
                     instance-of classes (public/private, school type), student
                     counts, dissolution dates and French labels. Wikimedia
                     rate-limits its query service, so this stage is slow by
                     design (one request per minute) and can be skipped.
    build            Offline: merge, filter defunct/non-teaching entries,
                     classify, de-duplicate and write
                     ``project/data/eu_universities.json.gz``.

Usage:
    python3 project/tools/build_eu_dataset.py fetch-openalex
    python3 project/tools/build_eu_dataset.py fetch-places
    python3 project/tools/build_eu_dataset.py fetch-eter          # ~80 MB download
    python3 project/tools/build_eu_dataset.py fetch-wikidata      # optional, ~10 min
    python3 project/tools/build_eu_dataset.py fetch-fields        # optional, ~20 min (needs a first `build`)
    python3 project/tools/build_eu_dataset.py build

Raw downloads are cached in ``project/build/raw`` (git-ignored) so ``build`` can
be re-run and tuned without touching the network.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterable

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT.parent))

DEFAULT_RAW_DIR = PROJECT_ROOT / "build" / "raw"
DEFAULT_OUT = PROJECT_ROOT / "data" / "eu_universities.json.gz"

# Generic, contact-free client name (Wikimedia/OpenAlex both ask for a descriptive UA).
USER_AGENT = "unisup-dataset-builder/1.0 (open-data student orientation project)"

OPENALEX_URL = "https://api.openalex.org/institutions"
OPENALEX_SELECT = ",".join(
    [
        "id",
        "display_name",
        "display_name_alternatives",
        "display_name_acronyms",
        "country_code",
        "type",
        "homepage_url",
        "works_count",
        "cited_by_count",
        "ids",
        "geo",
        "topic_share",
        "status",
        "lineage",
    ]
)
WIKIDATA_URL = "https://query.wikidata.org/sparql"
# GeoNames-derived city list (CC BY 4.0), mirrored as a plain file on GitHub.
PLACES_URL = "https://raw.githubusercontent.com/lutangar/cities.json/master/cities.json"
DEFAULT_PLACES_OUT = PROJECT_ROOT / "data" / "eu_places.json.gz"
# Full ETER dump published by the ETER consortium on Zenodo (CC BY 4.0).
ETER_URL = "https://zenodo.org/api/records/7871040/files/ETER_fullDump_27042023.csv/content"
_HDR_USER_AGENT = "User-Agent"
_CITIES_JSON = "cities.json"
_PARAM_PER_PAGE = "per-page"
_OPENALEX_LOG = "[openalex]"
_ENC_UTF8 = "utf-8"


def _countries() -> list[str]:
    from project.server.countries import DATASET_COUNTRY_CODES

    return list(DATASET_COUNTRY_CODES)


def _get_json(url: str, *, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
              tries: int = 6, wait_on_429: float = 20.0, timeout: int = 90) -> dict[str, Any]:
    hdrs = {_HDR_USER_AGENT: USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers or {})
    last: Exception | None = None
    for attempt in range(tries):
        try:
            resp = requests.get(url, params=params, headers=hdrs, timeout=timeout)
        except requests.RequestException as exc:  # network blip
            last = exc
            time.sleep(min(60.0, 3.0 * (attempt + 1)))
            continue
        if resp.status_code == 429 or resp.status_code >= 500:
            retry_after = resp.headers.get("Retry-After")
            delay = float(retry_after) if retry_after and retry_after.isdigit() else wait_on_429 * (attempt + 1)
            print(f"  HTTP {resp.status_code} from {resp.url.split('?')[0]} - waiting {delay:.0f}s", flush=True)
            time.sleep(delay)
            last = RuntimeError(f"HTTP {resp.status_code}")
            continue
        resp.raise_for_status()
        return resp.json()
    raise RuntimeError(f"giving up on {url}: {last}")


# --------------------------------------------------------------------------- OpenAlex


def _reduce_openalex_topics(rec: dict[str, Any]) -> list[list[Any]]:
    topics: list[list[Any]] = []
    for t in rec.get("topic_share") or []:
        value = t.get("value")
        if not value:
            continue
        topics.append([
            (t.get("field") or {}).get("display_name") or "",
            (t.get("subfield") or {}).get("display_name") or "",
            round(float(value), 5),
        ])
    return topics


def _oa_str(mapping: dict[str, Any], key: str) -> str:
    val = mapping.get(key)
    return val if val else ""


def _oa_id_tail(mapping: dict[str, Any], key: str) -> str:
    val = _oa_str(mapping, key)
    return str(val).rsplit("/", 1)[-1] if val else ""


def _reduce_openalex(rec: dict[str, Any]) -> dict[str, Any]:
    geo = rec.get("geo") if isinstance(rec.get("geo"), dict) else {}
    ids = rec.get("ids") if isinstance(rec.get("ids"), dict) else {}
    alt = rec.get("display_name_alternatives")
    acr = rec.get("display_name_acronyms")
    lineage = rec.get("lineage")
    return {
        "oa": _oa_id_tail(rec, "id"),
        "ror": _oa_id_tail(ids, "ror") or _oa_id_tail(rec, "ror"),
        "wd": _oa_id_tail(ids, "wikidata"),
        "name": _oa_str(rec, "display_name"),
        "alt": list(alt[:8]) if alt else [],
        "acr": list(acr[:4]) if acr else [],
        "cc": _oa_str(rec, "country_code"),
        "url": _oa_str(rec, "homepage_url"),
        "works": int(rec.get("works_count", 0) or 0),
        "cites": int(rec.get("cited_by_count", 0) or 0),
        "status": _oa_str(rec, "status"),
        "lineage": len(lineage) if lineage else 0,
        "city": _oa_str(geo, "city"),
        "region": _oa_str(geo, "region"),
        "lat": geo.get("latitude"),
        "lon": geo.get("longitude"),
        "geoname": _oa_str(geo, "geonames_city_id"),
        "topics": _reduce_openalex_topics(rec),
    }


def _fetch_openalex_country(cc: str, target: Path) -> None:
    by_id: dict[str, dict[str, Any]] = {}
    expected = 0
    page = 1
    while True:
        data = _get_json(
            OPENALEX_URL,
            params={
                "filter": f"country_code:{cc},type:education",
                _PARAM_PER_PAGE: 200,
                "select": OPENALEX_SELECT,
                "sort": "works_count:desc",
                "page": page,
            },
        )
        expected = int((data.get("meta") or {}).get("count") or 0)
        results = data.get("results", [])
        for r in results:
            reduced = _reduce_openalex(r)
            by_id[reduced["oa"]] = reduced
        if len(results) < 200 or len(by_id) >= expected or page >= 50:
            break
        page += 1
        time.sleep(0.2)
    rows = list(by_id.values())
    if len(rows) < expected:
        print(f"{_OPENALEX_LOG} {cc}: WARNING got {len(rows)} of {expected} (unstable paging); re-run to retry", flush=True)
        return
    tmp = target.with_suffix(".tmp")
    with tmp.open("w", encoding=_ENC_UTF8) as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(target)
    print(f"{_OPENALEX_LOG} {cc}: {len(rows)} institutions", flush=True)


def fetch_openalex(raw_dir: Path, countries: Iterable[str]) -> None:
    out_dir = raw_dir / "openalex"
    out_dir.mkdir(parents=True, exist_ok=True)
    for cc in countries:
        target = out_dir / f"{cc}.jsonl"
        if target.exists() and target.stat().st_size > 0:
            print(f"{_OPENALEX_LOG} {cc}: cached", flush=True)
            continue
        _fetch_openalex_country(cc, target)


def load_openalex(raw_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for path in sorted((raw_dir / "openalex").glob("*.jsonl")):
        with path.open(encoding=_ENC_UTF8) as fh:
            rows.extend(json.loads(line) for line in fh if line.strip())
    return rows


# --------------------------------------------------------------------------- Wikidata

WIKIDATA_BATCH = 250
WIKIDATA_PAUSE_SECONDS = 65.0

_WD_QUERY = """
SELECT ?item
       (SAMPLE(?en) AS ?label_en)
       (SAMPLE(?fr) AS ?label_fr)
       (MAX(?stu) AS ?students)
       (MIN(?inc) AS ?inception)
       (MAX(?gone) AS ?dissolved)
       (GROUP_CONCAT(DISTINCT ?clsLabel; separator="|") AS ?classes)
WHERE {
  VALUES ?item { %s }
  OPTIONAL { ?item rdfs:label ?en FILTER(LANG(?en) = "en") }
  OPTIONAL { ?item rdfs:label ?fr FILTER(LANG(?fr) = "fr") }
  OPTIONAL { ?item wdt:P2196 ?stu }
  OPTIONAL { ?item wdt:P571 ?inc }
  OPTIONAL { ?item wdt:P576 ?gone }
  OPTIONAL { ?item wdt:P31 ?cls . ?cls rdfs:label ?clsLabel FILTER(LANG(?clsLabel) = "en") }
}
GROUP BY ?item
"""


def fetch_wikidata(raw_dir: Path, pause: float = WIKIDATA_PAUSE_SECONDS) -> None:
    out_dir = raw_dir / "wikidata"
    out_dir.mkdir(parents=True, exist_ok=True)
    qids = sorted({r["wd"] for r in load_openalex(raw_dir) if r.get("wd") and r.get("status") == "active"})
    batches = [qids[i : i + WIKIDATA_BATCH] for i in range(0, len(qids), WIKIDATA_BATCH)]
    print(f"[wikidata] {len(qids)} ids in {len(batches)} batches (1 request / {pause:.0f}s)", flush=True)
    for idx, batch in enumerate(batches):
        target = out_dir / f"batch_{idx:03d}.json"
        if target.exists() and target.stat().st_size > 0:
            continue
        query = _WD_QUERY % " ".join(f"wd:{q}" for q in batch)
        data = _get_json(
            WIKIDATA_URL,
            params={"query": query, "format": "json"},
            headers={"Accept": "application/sparql-results+json"},
            wait_on_429=pause,
            timeout=120,
        )
        bindings = (data.get("results") or {}).get("bindings") or []
        slim = []
        for b in bindings:
            slim.append({k: v.get("value", "") for k, v in b.items()})
        tmp = target.with_suffix(".tmp")
        tmp.write_text(json.dumps(slim, ensure_ascii=False), encoding=_ENC_UTF8)
        tmp.replace(target)
        print(f"[wikidata] batch {idx + 1}/{len(batches)}: {len(slim)} entities", flush=True)
        if idx < len(batches) - 1:
            time.sleep(pause)


def load_wikidata(raw_dir: Path) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for path in sorted((raw_dir / "wikidata").glob("batch_*.json")):
        for row in json.loads(path.read_text(encoding=_ENC_UTF8)):
            qid = str(row.get("item", "")).rsplit("/", 1)[-1]
            if qid:
                out[qid] = row
    return out


# --------------------------------------------------------------------------- study-field mix (OpenAlex works)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
OPENALEX_SUBFIELDS_URL = "https://api.openalex.org/subfields"
FIELDS_PAUSE_SECONDS = 0.1
FIELDS_WORKERS = 4


def _fetch_subfield_map(raw_dir: Path) -> dict[str, str]:
    """OpenAlex sub-field display name -> parent field display name (cached)."""
    target = raw_dir / "fields" / "subfields.json"
    if target.exists() and target.stat().st_size > 0:
        return json.loads(target.read_text(encoding=_ENC_UTF8))
    mapping: dict[str, str] = {}
    page = 1
    while True:
        data = _get_json(OPENALEX_SUBFIELDS_URL, params={_PARAM_PER_PAGE: 200, "page": page, "select": "display_name,field"})
        rows = data.get("results") or []
        for row in rows:
            mapping[row["display_name"]] = (row.get("field") or {}).get("display_name") or ""
        if len(rows) < 200:
            break
        page += 1
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(mapping, ensure_ascii=False), encoding=_ENC_UTF8)
    return mapping


def fetch_fields(raw_dir: Path, source: Path = DEFAULT_OUT) -> None:
    """Group each institution's works by sub-field (one small request per institution)."""
    import gzip

    if not source.exists():
        raise SystemExit("run `build` once first: the institution list is taken from its output")
    with gzip.open(source, "rt", encoding=_ENC_UTF8) as fh:
        # Institutions that only exist in ETER have no OpenAlex works to group.
        ids = [r["id"] for r in json.load(fh)["institutions"] if r["id"].startswith("I")]
    subfields = _fetch_subfield_map(raw_dir)
    out_file = raw_dir / "fields" / "groups.jsonl"
    done: set[str] = set()
    if out_file.exists():
        for line in out_file.read_text(encoding=_ENC_UTF8).splitlines():
            if line.strip():
                done.add(json.loads(line)["oa"])
    todo = [i for i in ids if i not in done]
    print(f"[fields] {len(todo)} of {len(ids)} institutions to fetch", flush=True)
    lock = threading.Lock()
    counter = {"n": 0}

    def fetch_one(oa: str) -> None:
        data = _get_json(
            OPENALEX_WORKS_URL,
            params={
                "filter": f"authorships.institutions.lineage:{oa}",
                "group_by": "primary_topic.subfield.id",
                _PARAM_PER_PAGE: 200,
            },
            tries=4,
        )
        groups = [
            [subfields.get(g.get("key_display_name", ""), ""), g.get("key_display_name", ""), int(g.get("count") or 0)]
            for g in data.get("group_by") or []
            if g.get("count")
        ]
        with lock:
            fh.write(json.dumps({"oa": oa, "groups": groups}, ensure_ascii=False) + "\n")
            fh.flush()
            counter["n"] += 1
            if counter["n"] % 100 == 0:
                print(f"[fields] {counter['n']}/{len(todo)}", flush=True)
        time.sleep(FIELDS_PAUSE_SECONDS)

    # A few polite parallel workers: OpenAlex allows ~10 requests/second without a key.
    with out_file.open("a", encoding=_ENC_UTF8) as fh, ThreadPoolExecutor(max_workers=FIELDS_WORKERS) as pool:
        list(pool.map(fetch_one, todo))


def load_field_groups(raw_dir: Path) -> dict[str, list[list[Any]]]:
    out: dict[str, list[list[Any]]] = {}
    path = raw_dir / "fields" / "groups.jsonl"
    if not path.exists():
        return out
    for line in path.read_text(encoding=_ENC_UTF8).splitlines():
        if line.strip():
            row = json.loads(line)
            out[row["oa"]] = row["groups"]
    return out


# --------------------------------------------------------------------------- ETER (official register)


def fetch_eter(raw_dir: Path) -> Path:
    target = raw_dir / "eter" / "eter.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size > 0:
        print("[eter] cached", flush=True)
        return target
    with requests.get(ETER_URL, headers={_HDR_USER_AGENT: USER_AGENT}, timeout=300, stream=True) as resp:
        resp.raise_for_status()
        tmp = target.with_suffix(".tmp")
        with tmp.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
        tmp.replace(target)
    print(f"[eter] downloaded {target.stat().st_size / 1e6:.1f} MB", flush=True)
    return target


# --------------------------------------------------------------------------- places (home-town gazetteer)


def fetch_places(raw_dir: Path) -> Path:
    target = raw_dir / "places" / _CITIES_JSON
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.stat().st_size > 0:
        print("[places] cached", flush=True)
        return target
    with requests.get(PLACES_URL, headers={_HDR_USER_AGENT: USER_AGENT}, timeout=180, stream=True) as resp:
        resp.raise_for_status()
        tmp = target.with_suffix(".tmp")
        with tmp.open("wb") as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
        tmp.replace(target)
    print(f"[places] downloaded {target.stat().st_size / 1e6:.1f} MB", flush=True)
    return target


def build_places(raw_dir: Path, out_path: Path) -> int:
    """Write the compact EU/EFTA gazetteer: [[name, lat, lon, country, subdivision], ...]."""
    import gzip

    from project.server.countries import DATASET_COUNTRY_CODES

    src = raw_dir / "places" / _CITIES_JSON
    if not src.exists():
        raise SystemExit("no places file - run the fetch-places stage first")
    wanted = set(DATASET_COUNTRY_CODES)
    rows = []
    for c in json.loads(src.read_text(encoding=_ENC_UTF8)):
        if c.get("country") not in wanted:
            continue
        try:
            lat, lon = round(float(c["lat"]), 4), round(float(c["lng"]), 4)
        except (KeyError, ValueError):
            continue
        rows.append([c["name"], lat, lon, c["country"], c.get("admin2") or c.get("admin1") or ""])
    rows.sort(key=lambda r: (r[3], r[0], r[4]))
    payload = {
        "version": 1,
        "source": {"name": "GeoNames", "url": "https://www.geonames.org", "license": "CC BY 4.0"},
        "count": len(rows),
        "places": rows,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out_path, "wt", encoding=_ENC_UTF8, compresslevel=9) as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"wrote {out_path} ({out_path.stat().st_size / 1024:.0f} KiB, {len(rows)} places)")
    return len(rows)


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["fetch-openalex", "fetch-wikidata", "fetch-fields", "fetch-places", "fetch-eter", "build", "all"])
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--countries", help="comma separated ISO2 subset (default: EU27 + EFTA + UK)")
    args = parser.parse_args(argv)

    countries = [c.strip().upper() for c in args.countries.split(",")] if args.countries else _countries()
    if args.stage in ("fetch-openalex", "all"):
        fetch_openalex(args.raw_dir, countries)
    if args.stage in ("fetch-wikidata", "all"):
        fetch_wikidata(args.raw_dir)
    if args.stage == "fetch-fields":  # not part of `all`: it needs a first `build`
        fetch_fields(args.raw_dir, args.out)
    if args.stage in ("fetch-places", "all"):
        fetch_places(args.raw_dir)
    if args.stage in ("fetch-eter", "all"):
        fetch_eter(args.raw_dir)
    if args.stage in ("build", "all"):
        from project.tools import eu_dataset_build

        eu_dataset_build.build(args.raw_dir, args.out)
        if (args.raw_dir / "places" / _CITIES_JSON).exists():
            build_places(args.raw_dir, DEFAULT_PLACES_OUT if args.out == DEFAULT_OUT else args.out.with_name("eu_places.json.gz"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
