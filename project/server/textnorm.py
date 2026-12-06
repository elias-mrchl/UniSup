"""Accent- and case-insensitive text folding shared by the whole backend.

Place and institution names arrive in many scripts and spellings
("Zürich", "ZURICH", "Łódź", "Kraków", "Århus", "Aix-en-Provence").
Every lookup (cities, universities, countries) goes through :func:`fold` so
that the same normalisation is used when data is stored and when it is queried.
"""

import re
import unicodedata

# Letters that NFKD does not decompose into base letter + combining mark.
_SPECIAL = str.maketrans(
    {
        "ß": "ss",
        "ø": "o",
        "Ø": "o",
        "æ": "ae",
        "Æ": "ae",
        "œ": "oe",
        "Œ": "oe",
        "đ": "d",
        "Đ": "d",
        "ð": "d",
        "Ð": "d",
        "þ": "th",
        "Þ": "th",
        "ł": "l",
        "Ł": "l",
        "ı": "i",
    }
)
_NON_ALNUM = re.compile(r"[^0-9a-z]+")


def fold(value: object) -> str:
    """Lower-case, strip accents and collapse every non-alphanumeric run to one space."""
    if value is None:
        return ""
    text = str(value).translate(_SPECIAL)
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return _NON_ALNUM.sub(" ", stripped.lower()).strip()


MAX_QUERY_TOKENS = 8


def tokens(value: object) -> list[str]:
    """Folded whitespace-separated tokens of ``value``."""
    folded = fold(value)
    return folded.split() if folded else []


def query_tokens(value: object) -> list[str]:
    """Tokens of a user-typed search string, bounded so a hostile query stays cheap."""
    return tokens(str(value or "")[:200])[:MAX_QUERY_TOKENS]


def contains_phrase(haystack: object, needle: object) -> bool:
    """True when the folded ``needle`` occurs in ``haystack`` on whole-word boundaries.

    ``contains_phrase("Venice", "nice")`` is False while
    ``contains_phrase("Nice Cote d'Azur", "nice")`` is True. Plain substring
    tests are what made "nice" match "Venice" and "art" match "Marburg".
    """
    hay = fold(haystack)
    ned = fold(needle)
    if not hay or not ned:
        return False
    return f" {ned} " in f" {hay} "
