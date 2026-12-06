"""Translation helpers for the UniSup backend across all 24 official EU languages."""

import json
from pathlib import Path
from typing import Any, Mapping, Optional

from . import config

with Path(__file__).with_name("i18n_messages.json").open(encoding="utf-8") as _fh:
    MESSAGES: dict[str, dict[str, str]] = json.load(_fh)


def normalize_lang(raw: Optional[str]) -> str:
    """Return the supported language code for a tag/Accept-Language header (default: en)."""
    if not raw:
        return config.DEFAULT_LANG
    short = raw.strip().lower().split(",")[0].split(";")[0].split("-")[0]
    return short if short in config.SUPPORTED_LANGS else config.DEFAULT_LANG


def resolve_lang(
    query_params: Mapping[str, list[str]],
    headers: Mapping[str, str],
    user: Optional[Mapping[str, Any]] = None,
) -> str:
    """Determine request language from query string, user profile, or header."""
    if "lang" in query_params and query_params["lang"]:
        return normalize_lang(query_params["lang"][0])
    if user and user.get("preferred_lang"):
        return normalize_lang(str(user["preferred_lang"]))
    accept_lang = headers.get("Accept-Language") or headers.get("accept-language")
    return normalize_lang(accept_lang)


def msg(key: str, lang: str) -> str:
    """Fetch a localized status or error message."""
    safe_lang = normalize_lang(lang)
    bucket = MESSAGES.get(safe_lang, MESSAGES["en"])
    return bucket.get(key, MESSAGES["en"].get(key, key))


def pick_localized(row: Mapping[str, Any], field_base: str, lang: str) -> Any:
    """Return localized column `<field_base>_<lang>` with English fallback."""
    safe_lang = normalize_lang(lang)
    key = f"{field_base}_{safe_lang}"
    if key in row.keys() if hasattr(row, "keys") else key in row:
        val = row[key]
        if val:
            return val
    return row[f"{field_base}_en"]
