"""EU / EFTA country reference data (single source of truth for the backend).

The app targets every EU member state. EFTA countries (CH, NO, IS, LI) are
kept because their universities take part in Erasmus+ and were already part of
the demo data, and the United Kingdom because many EU students still go there. ``PUBLIC_TUITION_EUR`` holds *indicative*, rounded annual
statutory fees for EU students at public institutions (bachelor level); they
are used only as flagged estimates where an institution publishes no figure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from .textnorm import fold


@dataclass(frozen=True)
class Country:
    code: str
    iso3: str
    name_en: str
    name_fr: str
    name_native: str
    eu_member: bool = True


_COUNTRY_ROWS: tuple[Country, ...] = (
    Country("AT", "AUT", "Austria", "Autriche", "Österreich"),
    Country("BE", "BEL", "Belgium", "Belgique", "België / Belgique"),
    Country("BG", "BGR", "Bulgaria", "Bulgarie", "България"),
    Country("HR", "HRV", "Croatia", "Croatie", "Hrvatska"),
    Country("CY", "CYP", "Cyprus", "Chypre", "Κύπρος"),
    Country("CZ", "CZE", "Czechia", "Tchéquie", "Česko"),
    Country("DK", "DNK", "Denmark", "Danemark", "Danmark"),
    Country("EE", "EST", "Estonia", "Estonie", "Eesti"),
    Country("FI", "FIN", "Finland", "Finlande", "Suomi"),
    Country("FR", "FRA", "France", "France", "France"),
    Country("DE", "DEU", "Germany", "Allemagne", "Deutschland"),
    Country("GR", "GRC", "Greece", "Grèce", "Ελλάδα"),
    Country("HU", "HUN", "Hungary", "Hongrie", "Magyarország"),
    Country("IE", "IRL", "Ireland", "Irlande", "Éire"),
    Country("IT", "ITA", "Italy", "Italie", "Italia"),
    Country("LV", "LVA", "Latvia", "Lettonie", "Latvija"),
    Country("LT", "LTU", "Lithuania", "Lituanie", "Lietuva"),
    Country("LU", "LUX", "Luxembourg", "Luxembourg", "Lëtzebuerg"),
    Country("MT", "MLT", "Malta", "Malte", "Malta"),
    Country("NL", "NLD", "Netherlands", "Pays-Bas", "Nederland"),
    Country("PL", "POL", "Poland", "Pologne", "Polska"),
    Country("PT", "PRT", "Portugal", "Portugal", "Portugal"),
    Country("RO", "ROU", "Romania", "Roumanie", "România"),
    Country("SK", "SVK", "Slovakia", "Slovaquie", "Slovensko"),
    Country("SI", "SVN", "Slovenia", "Slovénie", "Slovenija"),
    Country("ES", "ESP", "Spain", "Espagne", "España"),
    Country("SE", "SWE", "Sweden", "Suède", "Sverige"),
    # EFTA / EEA - Erasmus+ programme countries already present in the data.
    Country("CH", "CHE", "Switzerland", "Suisse", "Schweiz / Suisse / Svizzera", eu_member=False),
    Country("NO", "NOR", "Norway", "Norvège", "Norge", eu_member=False),
    Country("IS", "ISL", "Iceland", "Islande", "Ísland", eu_member=False),
    Country("LI", "LIE", "Liechtenstein", "Liechtenstein", "Liechtenstein", eu_member=False),
    # Left the EU in 2020 but still a major study destination for EU students.
    Country("GB", "GBR", "United Kingdom", "Royaume-Uni", "United Kingdom", eu_member=False),
)

COUNTRIES: dict[str, Country] = {c.code: c for c in _COUNTRY_ROWS}
EU_MEMBER_CODES: tuple[str, ...] = tuple(c.code for c in _COUNTRY_ROWS if c.eu_member)
DATASET_COUNTRY_CODES: tuple[str, ...] = tuple(c.code for c in _COUNTRY_ROWS)

# Extra spellings people actually type (all compared after fold()).
_ALIASES: dict[str, str] = {
    "el": "GR",
    "czech republic": "CZ",
    "tchequie": "CZ",
    "the netherlands": "NL",
    "holland": "NL",
    "nederland": "NL",
    "belgie": "BE",
    "belgique": "BE",
    "osterreich": "AT",
    "deutschland": "DE",
    "espana": "ES",
    "italia": "IT",
    "suisse": "CH",
    "schweiz": "CH",
    "svizzera": "CH",
    "svizra": "CH",
    "norge": "NO",
    "sverige": "SE",
    "suomi": "FI",
    "danmark": "DK",
    "polska": "PL",
    "eire": "IE",
    "republic of ireland": "IE",
    "slovak republic": "SK",
    "grece": "GR",
    "hellas": "GR",
    "luxemburg": "LU",
    "uk": "GB",
    "great britain": "GB",
    "britain": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "royaume uni": "GB",
    "angleterre": "GB",
    "ecosse": "GB",
}

_LOOKUP: dict[str, str] = {}
for _c in _COUNTRY_ROWS:
    for _key in (_c.code, _c.iso3, _c.name_en, _c.name_fr, *_c.name_native.split(" / ")):
        _LOOKUP[fold(_key)] = _c.code
_LOOKUP.update({fold(k): v for k, v in _ALIASES.items()})

_PAREN_CODE = re.compile(r"\(([A-Za-z]{2,3})\)\s*$")

# Indicative annual statutory fees (EUR) for EU students, public bachelor level.
PUBLIC_TUITION_EUR: dict[str, float] = {
    "AT": 50.0, "BE": 1000.0, "BG": 700.0, "HR": 1000.0, "CY": 0.0, "CZ": 0.0,
    "DK": 0.0, "EE": 0.0, "FI": 0.0, "FR": 170.0, "DE": 500.0, "GR": 0.0,
    "HU": 0.0, "IE": 3000.0, "IT": 1200.0, "LV": 0.0, "LT": 0.0, "LU": 400.0,
    "MT": 0.0, "NL": 2700.0, "PL": 0.0, "PT": 700.0, "RO": 0.0, "SK": 0.0,
    "SI": 0.0, "ES": 1200.0, "SE": 0.0, "CH": 1300.0, "NO": 0.0, "IS": 500.0,
    "LI": 2000.0,
    # Since Brexit, EU students (except Irish citizens) pay international fees in the UK.
    "GB": 20000.0,
}


def normalize_country(raw: object) -> str:
    """Return the ISO-3166 alpha-2 code for a name/ISO2/ISO3, or '' when unknown.

    Accepts "France", "FR", "FRA", "Allemagne", "Deutschland", "France (FR)".
    Any other two-letter alphabetic value is passed through upper-cased so that
    a home country outside the dataset such as "US" is still stored consistently.
    """
    text = str(raw or "").strip()
    if not text:
        return ""
    match = _PAREN_CODE.search(text)
    if match and fold(match.group(1)) in _LOOKUP:
        return _LOOKUP[fold(match.group(1))]
    hit = _LOOKUP.get(fold(text))
    if hit:
        return hit
    if len(text) == 2 and text.isalpha():
        return text.upper()
    return ""


def is_dataset_country(code: object) -> bool:
    return str(code or "").upper() in COUNTRIES


def country_name(code: object, lang: str = "en") -> str:
    entry: Optional[Country] = COUNTRIES.get(str(code or "").upper())
    if entry is None:
        return str(code or "")
    return entry.name_fr if lang == "fr" else entry.name_en


def list_countries(lang: str = "en", counts: Optional[dict[str, int]] = None) -> list[dict[str, object]]:
    """Countries for the onboarding picker, alphabetised by their localised name."""
    out = []
    for c in COUNTRIES.values():
        out.append(
            {
                "code": c.code,
                "name": c.name_fr if lang == "fr" else c.name_en,
                "name_en": c.name_en,
                "name_fr": c.name_fr,
                "name_native": c.name_native,
                "eu_member": c.eu_member,
                "university_count": int((counts or {}).get(c.code, 0)),
            }
        )
    out.sort(key=lambda r: fold(r["name"]))
    return out
