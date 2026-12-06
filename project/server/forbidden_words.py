"""Database-backed forbidden word list and username moderation."""

from __future__ import annotations

import sqlite3
from typing import Optional

from .textnorm import fold

_LEET_SYMBOLS = str.maketrans({"@": "a", "$": "s", "!": "i"})
_LEET_DIGITS = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b"})

DEFAULT_FORBIDDEN_WORDS: dict[str, tuple[str, ...]] = {
    "profanity": (
        # French
        "merde", "putain", "pute", "salope", "salop", "connard", "connasse",
        "encule", "enculer", "enculee", "batard", "batarde", "fdp", "ntm",
        "nique", "niquer", "tapette", "gouine", "bougnoule", "negro", "negre",
        "youpin", "branleur", "branleuse", "couille", "couilles", "bite",
        "chibre", "chatte", "bordel", "abruti", "abrutie", "cretin", "debile",
        "petasse", "pouffiasse", "salaud", "ordure", "fumier", "enfoire",
        "pd", "tantouze", "bamboula", "feuj",
        # English
        "fuck", "fucker", "fucking", "motherfucker", "shit", "shitty",
        "bullshit", "bitch", "bitches", "asshole", "bastard", "dick", "cock",
        "pussy", "cunt", "whore", "slut", "faggot", "fag", "nigger", "nigga",
        "retard", "retarded", "wanker", "twat", "prick", "dumbass", "jackass",
        "cocksucker", "blowjob", "porn", "porno", "pornhub", "xxx",
        # Hate / extremist
        "nazi", "hitler", "kkk", "daesh", "isis",
    ),
    "reserved": (
        "admin", "administrator", "administrateur", "administratrice",
        "root", "system", "systeme", "moderator", "moderateur", "moderatrice",
        "modo", "support", "staff", "official", "officiel", "officielle",
        "unisup", "superuser", "sysadmin", "helpdesk", "webmaster",
        "postmaster", "security", "securite", "owner", "fondateur", "founder",
        "null", "undefined",
    ),
}


def seed_forbidden_words(conn: sqlite3.Connection) -> None:
    """Populate the forbidden_words table idempotently."""
    rows = [
        (fold(word), category)
        for category, words in DEFAULT_FORBIDDEN_WORDS.items()
        for word in words
        if fold(word)
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO forbidden_words (word, category) VALUES (?, ?)",
        rows,
    )


def load_forbidden_words(conn: sqlite3.Connection, category: Optional[str] = None) -> set[str]:
    """Load normalized forbidden words from SQLite."""
    try:
        if category:
            rows = conn.execute(
                "SELECT word FROM forbidden_words WHERE category = ?",
                (category,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT word FROM forbidden_words").fetchall()
        return {str(r["word"]) for r in rows if r["word"]}
    except sqlite3.OperationalError:
        if category:
            return {fold(w) for w in DEFAULT_FORBIDDEN_WORDS.get(category, ()) if fold(w)}
        return {
            fold(w)
            for words in DEFAULT_FORBIDDEN_WORDS.values()
            for w in words
            if fold(w)
        }


def list_forbidden_words(conn: sqlite3.Connection, category: Optional[str] = None) -> list[dict[str, str]]:
    """Return all forbidden words ordered by category and word."""
    if category:
        rows = conn.execute(
            "SELECT id, word, category, created_at FROM forbidden_words WHERE category = ? ORDER BY word",
            (category,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, word, category, created_at FROM forbidden_words ORDER BY category, word"
        ).fetchall()
    return [dict(r) for r in rows]


def add_forbidden_word(conn: sqlite3.Connection, word: str, category: str = "profanity") -> bool:
    """Insert a normalized forbidden word; returns True if added, False if invalid or duplicate."""
    normalized = fold(word)
    if not normalized:
        return False
    cur = conn.execute(
        "INSERT OR IGNORE INTO forbidden_words (word, category) VALUES (?, ?)",
        (normalized, category.strip() or "profanity"),
    )
    conn.commit()
    return cur.rowcount > 0


def remove_forbidden_word(conn: sqlite3.Connection, word: str) -> bool:
    """Delete a forbidden word by its normalized value; returns True if deleted."""
    normalized = fold(word)
    if not normalized:
        return False
    cur = conn.execute("DELETE FROM forbidden_words WHERE word = ?", (normalized,))
    conn.commit()
    return cur.rowcount > 0


def _collapsed_single_chars(tokens: list[str]) -> list[str]:
    """Join consecutive single-character tokens (e.g. 'f u c k' -> 'fuck')."""
    joined: list[str] = []
    buf: list[str] = []
    for tok in tokens:
        if len(tok) == 1:
            buf.append(tok)
        else:
            if len(buf) >= 2:
                joined.append("".join(buf))
            buf.clear()
    if len(buf) >= 2:
        joined.append("".join(buf))
    return joined


def find_forbidden_word(
    conn: sqlite3.Connection,
    name: str,
    *,
    category: Optional[str] = None,
) -> Optional[str]:
    """Return the matched forbidden word if ``name`` violates the blocklist, else None."""
    folded = fold(str(name or "").translate(_LEET_SYMBOLS))
    if not folded:
        return None

    banned = load_forbidden_words(conn, category=category)
    if not banned:
        return None

    raw_tokens = folded.split()
    candidates: list[str] = []
    for tok in raw_tokens + _collapsed_single_chars(raw_tokens):
        trimmed = tok.strip("0123456789")
        candidates.append(tok)
        candidates.append(tok.translate(_LEET_DIGITS))
        if trimmed and trimmed != tok:
            candidates.append(trimmed)
            candidates.append(trimmed.translate(_LEET_DIGITS))

    for cand in candidates:
        if cand in banned:
            return cand
    return None
