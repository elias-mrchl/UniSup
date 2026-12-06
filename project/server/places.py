"""Home-town gazetteer for the whole EU (+ EFTA).

``project/data/eu_places.json.gz`` holds ~59k populated places derived from
GeoNames (CC BY 4.0, see ``project/data/NOTICE.md``). It answers two questions:

* *autocomplete* - "which town do you live in?" once the country is chosen;
* *resolution*   - turn a typed town into coordinates so the search engine can
  rank universities by real distance instead of a hard-coded 38-city table.

Names in the data mix endonyms ("Köln") and English exonyms ("Munich"), so a
curated alias table lets people type either ("Cologne", "München", "Wien").
Everything is accent/case-insensitive through :func:`textnorm.fold`.
"""

from __future__ import annotations

import bisect
import gzip
import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from . import config
from .countries import COUNTRIES, normalize_country
from .textnorm import fold

PLACES_PATH = config.DATA_DIR / "eu_places.json.gz"


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    country: str
    subdivision: str = ""


# Names that denote the same town. Scoped by country because e.g. Bergen is in
# Norway and in Belgium. Every spelling is folded when the table is loaded.
_ALIAS_GROUPS: dict[str, tuple[tuple[str, ...], ...]] = {
    "DE": (
        ("cologne", "koln"), ("munich", "munchen"), ("nuremberg", "nurnberg"), ("hanover", "hannover"),
        ("brunswick", "braunschweig"), ("aix la chapelle", "aachen"), ("frankfurt", "frankfurt am main"),
        ("freiburg", "freiburg im breisgau"), ("mainz", "mayence"),
    ),
    "AT": (("vienna", "wien"),),
    "CZ": (("prague", "praha"), ("brno", "bruenn"), ("pilsen", "plzen")),
    "PL": (
        ("warsaw", "warszawa"), ("cracow", "krakow"), ("wroclaw", "breslau"), ("poznan", "posen"),
        ("gdansk", "danzig"), ("szczecin", "stettin"),
    ),
    "PT": (("lisbon", "lisboa"), ("oporto", "porto")),
    "IT": (
        ("rome", "roma"), ("milan", "milano"), ("naples", "napoli"), ("florence", "firenze"),
        ("venice", "venezia"), ("turin", "torino"), ("genoa", "genova"), ("padua", "padova"),
        ("mantua", "mantova"), ("syracuse", "siracusa"),
    ),
    "GR": (
        ("athens", "athina", "athinai"), ("thessaloniki", "salonica", "thessalonike"), ("patras", "patra"),
        ("heraklion", "irakleio", "iraklion"),
    ),
    "DK": (("copenhagen", "kobenhavn"), ("aarhus", "arhus")),
    "SE": (("gothenburg", "goteborg"),),
    "BE": (
        ("brussels", "bruxelles", "brussel"), ("antwerp", "antwerpen", "anvers"), ("ghent", "gent", "gand"),
        ("bruges", "brugge"), ("liege", "luik"), ("leuven", "louvain"), ("mons", "bergen"), ("namur", "namen"),
    ),
    "NL": (("the hague", "den haag", "s gravenhage"),),
    "LU": (("luxembourg", "luxembourg city", "luxemburg"),),
    "CH": (
        ("geneva", "geneve", "genf", "ginevra"), ("basel", "basle", "bale"), ("bern", "berne"),
        ("lucerne", "luzern", "lucerna"), ("zurich", "zuerich"), ("fribourg", "freiburg"),
    ),
    "RO": (("bucharest", "bucuresti"), ("cluj napoca", "cluj", "klausenburg"), ("iasi", "jassy")),
    "FI": (("helsinki", "helsingfors"), ("turku", "abo"), ("espoo", "esbo"), ("tampere", "tammerfors")),
    "HR": (("zagreb", "agram"),),
    "SK": (("bratislava", "pressburg"), ("kosice", "kassa")),
    "SI": (("ljubljana", "laibach"),),
    "LT": (("vilnius", "vilna"), ("kaunas", "kovno")),
    "EE": (("tallinn", "reval"), ("tartu", "dorpat")),
    "CY": (("nicosia", "lefkosia", "lefkosa"),),
    "MT": (("valletta", "il belt"),),
    "ES": (
        ("seville", "sevilla"), ("saragossa", "zaragoza"), ("a coruna", "la coruna", "corunna"),
        ("san sebastian", "donostia"), ("pamplona", "iruna"), ("palma", "palma de mallorca"),
        ("gerona", "girona"), ("lerida", "lleida"), ("orense", "ourense"),
    ),
    "IE": (("dublin", "baile atha cliath"), ("cork", "corcaigh"), ("galway", "gaillimh")),
    "FR": (("marseilles", "marseille"), ("strasbourg", "strassburg")),
    "GB": (("london", "londres"), ("edinburgh", "edimbourg"), ("cambridge",), ("oxford",)),
}


class Gazetteer:
    """In-memory, prefix-searchable index over the shipped places."""

    def __init__(self, rows: Iterable[Iterable[object]]) -> None:
        self.places: list[Place] = []
        self.by_key: dict[tuple[str, str], list[int]] = {}
        names: list[tuple[str, int]] = []
        for r in rows:
            try:
                name, lat, lon, cc, sub = r
                place = Place(str(name), float(lat), float(lon), str(cc), str(sub or ""))  # type: ignore[arg-type]
            except (TypeError, ValueError):
                continue
            key = fold(place.name)
            if not key:
                continue
            idx = len(self.places)
            self.places.append(place)
            self.by_key.setdefault((place.country, key), []).append(idx)
            names.append((key, idx))
        names.sort()
        self._sorted_keys = [k for k, _ in names]
        self._sorted_idx = [i for _, i in names]
        # alias spelling -> every spelling of its group, per country
        self._alias: dict[tuple[str, str], tuple[str, ...]] = {}
        for cc, groups in _ALIAS_GROUPS.items():
            for group in groups:
                folded = tuple(dict.fromkeys(fold(g) for g in group))
                for g in folded:
                    self._alias[(cc, g)] = folded

    def __len__(self) -> int:
        return len(self.places)

    def spellings(self, country: str, folded_name: str) -> tuple[str, ...]:
        return self._alias.get((country, folded_name), (folded_name,))

    def lookup(self, city: object, country: Optional[str] = None) -> list[Place]:
        """Exact (alias-aware) matches for a town name, optionally within one country."""
        key = fold(city)
        if not key:
            return []
        out: list[Place] = []
        seen: set[int] = set()
        countries = [country] if country else list(COUNTRIES)
        for cc in countries:
            for spelling in self.spellings(cc, key):
                for idx in self.by_key.get((cc, spelling), ()):
                    if idx not in seen:
                        seen.add(idx)
                        out.append(self.places[idx])
        return out

    def _collect_prefix_matches(self, q: str, wanted: Optional[str], found: dict[int, Place]) -> None:
        pos = bisect.bisect_left(self._sorted_keys, q)
        scanned = 0
        # A short prefix such as "a" matches thousands of names; keep the scan bounded
        # but large enough to see every country for realistic 2+ letter prefixes.
        max_scan = 60000 if wanted is None else 20000
        while pos < len(self._sorted_keys) and self._sorted_keys[pos].startswith(q) and scanned < max_scan:
            idx = self._sorted_idx[pos]
            place = self.places[idx]
            if wanted is None or place.country == wanted:
                found[idx] = place
            pos += 1
            scanned += 1

    def _collect_alias_matches(self, q: str, wanted: Optional[str], found: dict[int, Place]) -> None:
        for (cc, spelling), group in self._alias.items():
            if (wanted is not None and cc != wanted) or not spelling.startswith(q):
                continue
            for g in group:
                for idx in self.by_key.get((cc, g), ()):
                    found[idx] = self.places[idx]

    def search(
        self,
        query: object,
        country: Optional[str] = None,
        limit: int = 8,
        boost: Optional[Callable[[Place], bool]] = None,
    ) -> list[Place]:
        """Prefix autocomplete. ``boost(place)`` ranks towns that really host a university first."""
        q = fold(query)
        if not q:
            return []
        wanted = country if country in COUNTRIES else None
        found: dict[int, Place] = {}
        self._collect_prefix_matches(q, wanted, found)
        self._collect_alias_matches(q, wanted, found)

        def rank(item: tuple[int, Place]) -> tuple[int, int, int, str, int]:
            idx, place = item
            key = fold(place.name)
            return (
                0 if key == q else 1,
                0 if (boost is not None and boost(place)) else 1,
                len(key),
                key,
                idx,
            )

        ranked = sorted(found.items(), key=rank)
        return [p for _, p in ranked[: max(1, limit)]]


_lock = threading.Lock()
_cached: Optional[Gazetteer] = None
_cached_path: Optional[Path] = None


def load_rows(path: Optional[Path] = None) -> list[list[object]]:
    target = Path(path) if path else PLACES_PATH
    if not target.is_file():
        return []
    with gzip.open(target, "rt", encoding="utf-8") as fh:
        data = json.load(fh)
    return list(data.get("places", [])) if isinstance(data, dict) else []


def get_gazetteer(path: Optional[Path] = None) -> Gazetteer:
    """Process-wide lazily loaded gazetteer (empty when the data file is absent)."""
    global _cached, _cached_path
    target = Path(path) if path else PLACES_PATH
    with _lock:
        if _cached is None or _cached_path != target:
            _cached = Gazetteer(load_rows(target))
            _cached_path = target
        return _cached


def reset_cache() -> None:
    global _cached, _cached_path
    with _lock:
        _cached = None
        _cached_path = None


def hosts_university(
    place: Place,
    uni_cities: dict[tuple[str, str], tuple[float, float, str]],
    radius_km: float = 25.0,
) -> bool:
    """True when a university city of the same name lies within ``radius_km`` of this place.

    Name alone is not enough: "Munster" (a village in Lower Saxony) and "Münster" (the
    university city) fold to the same string.
    """
    from .eu_registry import _haversine_km

    entry = uni_cities.get((place.country, fold(place.name)))
    return entry is not None and _haversine_km(place.lat, place.lon, entry[0], entry[1]) <= radius_km


def university_city_index(conn) -> dict[tuple[str, str], tuple[float, float, str]]:
    """(country, folded city) -> (mean lat, mean lon, display name) over universities with coordinates."""
    acc: dict[tuple[str, str], list[float]] = {}
    names: dict[tuple[str, str], str] = {}
    for r in conn.execute(
        "SELECT country_code, city, city_norm, lat, lon FROM universities WHERE lat IS NOT NULL AND lon IS NOT NULL"
    ).fetchall():
        key = (normalize_country(r["country_code"]) or str(r["country_code"]).upper(), r["city_norm"] or fold(r["city"]))
        if not key[1]:
            continue
        bucket = acc.setdefault(key, [0.0, 0.0, 0.0])
        bucket[0] += r["lat"]
        bucket[1] += r["lon"]
        bucket[2] += 1
        names.setdefault(key, r["city"])
    index = {k: (v[0] / v[2], v[1] / v[2], names[k]) for k, v in acc.items()}
    # "Cologne" (OpenAlex) must also answer to "Köln" (gazetteer) and vice versa.
    gaz = get_gazetteer()
    for (cc, folded), value in list(index.items()):
        for spelling in gaz.spellings(cc, folded):
            index.setdefault((cc, spelling), value)
    return index


def resolve_home(
    conn,
    city: object,
    country: object = None,
) -> Optional[dict[str, object]]:
    """Resolve a typed home town to coordinates.

    Order: gazetteer (alias-aware) > a university city in the database. When
    several same-named towns exist, prefer the one that hosts a university (it is
    the one a student means), otherwise the first and flag ``ambiguous``.
    Returns ``{lat, lon, name, country, source, ambiguous}`` or None.
    """
    cc = normalize_country(country) or None
    text = str(city or "").strip()
    if not fold(text):
        return None
    uni_cities = university_city_index(conn)
    key = fold(text)

    candidates = get_gazetteer().lookup(text, cc)
    if candidates:
        hosting = [p for p in candidates if hosts_university(p, uni_cities)]
        pool = hosting or candidates
        place = pool[0]
        return {
            "lat": place.lat,
            "lon": place.lon,
            "name": place.name,
            "country": place.country,
            "source": "gazetteer",
            "ambiguous": len(pool) > 1,
        }

    hits = [
        (k, v)
        for k, v in uni_cities.items()
        if (cc is None or k[0] == cc) and key in get_gazetteer().spellings(k[0], k[1])
    ]
    if not hits:
        hits = [(k, v) for k, v in uni_cities.items() if (cc is None or k[0] == cc) and k[1] == key]
    if hits:
        (hit_cc, _), (lat, lon, name) = hits[0]
        return {
            "lat": lat,
            "lon": lon,
            "name": name,
            "country": hit_cc,
            "source": "university_city",
            "ambiguous": len(hits) > 1,
        }
    return None


def nearest_university_city(
    conn,
    lat: float,
    lon: float,
    country: Optional[str] = None,
) -> Optional[tuple[str, float]]:
    """Name of the closest university city (used to disambiguate homonym towns)."""
    from .eu_registry import _haversine_km

    best: Optional[tuple[str, float]] = None
    for (cc, _), (clat, clon, name) in university_city_index(conn).items():
        if country and cc != country:
            continue
        dist = _haversine_km(lat, lon, clat, clon)
        if dist < 1.0:
            continue  # the place itself
        if best is None or dist < best[1]:
            best = (name, dist)
    return best
