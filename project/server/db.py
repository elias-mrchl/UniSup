"""SQLite connection and initialization utilities."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from . import config
from .forbidden_words import seed_forbidden_words
from .seed_data import seed_initial_metadata

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

# Columns added to existing tables after the first release. executescript() only
# creates *missing tables*, so databases created by an older version need these
# ALTERs. Keep in sync with schema.sql.
USER_EXTRA_COLUMNS = {
    "onboarding_answers_json": "TEXT NOT NULL DEFAULT '{}'",
    "university_id": "INTEGER DEFAULT NULL",
}
UNIVERSITY_EXTRA_COLUMNS = {
    "region": "TEXT NOT NULL DEFAULT ''",
    "lat": "REAL DEFAULT NULL",
    "lon": "REAL DEFAULT NULL",
    "source": "TEXT NOT NULL DEFAULT 'curated'",
    "external_id": "TEXT NOT NULL DEFAULT ''",
    "ror_id": "TEXT NOT NULL DEFAULT ''",
    "wikidata_id": "TEXT NOT NULL DEFAULT ''",
    "students": "INTEGER DEFAULT NULL",
    "research_works": "INTEGER DEFAULT NULL",
    "field_profile_json": "TEXT NOT NULL DEFAULT '{}'",
    "has_admission_data": "INTEGER NOT NULL DEFAULT 1",
    "tuition_is_estimate": "INTEGER NOT NULL DEFAULT 0",
    "sector_known": "INTEGER NOT NULL DEFAULT 1",
    "city_norm": "TEXT NOT NULL DEFAULT ''",
    "search_text": "TEXT NOT NULL DEFAULT ''",
}
# Indexes on the columns above must be created *after* the migration.
POST_MIGRATION_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_universities_city_norm ON universities(country_code, city_norm)",
    "CREATE INDEX IF NOT EXISTS idx_universities_source ON universities(source)",
    "CREATE INDEX IF NOT EXISTS idx_universities_geo ON universities(lat, lon)",
)


@contextmanager
def get_connection(db_path: Optional[str] = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection and close it cleanly on exit."""
    target = db_path or config.DB_PATH
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        yield conn
    finally:
        conn.close()


def _ensure_columns(conn: sqlite3.Connection, table: str, columns: dict[str, str]) -> None:
    existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def _normalize_country_columns(conn: sqlite3.Connection) -> None:
    """Rewrite legacy "FRA" / "France" values to ISO-3166 alpha-2 ("FR")."""
    from .countries import normalize_country

    for table, column in (("users", "home_country"), ("universities", "country_code")):
        for row in conn.execute(f"SELECT DISTINCT {column} AS v FROM {table}").fetchall():
            value = row["v"] or ""
            normalized = normalize_country(value)
            if normalized and normalized != value:
                conn.execute(f"UPDATE {table} SET {column} = ? WHERE {column} = ?", (normalized, value))


def _migrate_parcoursup_formations(conn: sqlite3.Connection) -> bool:
    """Rename legacy parcoursup_formations (UNIQUE cod_aff_form) before schema_sql recreates it."""
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'parcoursup_formations'"
    ).fetchone()
    if not row or not row["sql"] or "UNIQUE (cod_aff_form, session)" in row["sql"]:
        return False
    conn.execute("ALTER TABLE parcoursup_formations RENAME TO _parcoursup_formations_old")
    return True


def _finish_parcoursup_migration(conn: sqlite3.Connection) -> None:
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(_parcoursup_formations_old)").fetchall()]
    new_cols = {r["name"] for r in conn.execute("PRAGMA table_info(parcoursup_formations)").fetchall()}
    shared = ", ".join(c for c in cols if c in new_cols and c != "id")
    if shared:
        conn.execute(f"INSERT OR IGNORE INTO parcoursup_formations ({shared}) SELECT {shared} FROM _parcoursup_formations_old")
    conn.execute("DROP TABLE _parcoursup_formations_old")


def init_db(db_path: Optional[str] = None, *, seed_universities: bool = False) -> None:
    """Apply schema.sql, migrate older databases and idempotently seed reference data.

    Always seeds the university categories and dynamic criteria. With
    ``seed_universities`` it also loads the curated demo universities and the EU
    higher-education register shipped in ``project/data`` (what the real server
    does at start-up; tests that need a tiny deterministic database leave it off).
    """
    # Local import: eu_registry has no dependency on this module, but keeping the
    # import here keeps `import db` cheap for tools that only need get_connection.
    from . import eu_registry, seed_data

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        migrated_psup = _migrate_parcoursup_formations(conn)
        conn.executescript(schema_sql)
        if migrated_psup:
            _finish_parcoursup_migration(conn)
        _ensure_columns(conn, "users", USER_EXTRA_COLUMNS)
        _ensure_columns(conn, "universities", UNIVERSITY_EXTRA_COLUMNS)
        for stmt in POST_MIGRATION_INDEXES:
            conn.execute(stmt)
        _normalize_country_columns(conn)
        seed_initial_metadata(conn)
        seed_forbidden_words(conn)
        if seed_universities:
            seed_data.seed_demo_universities(conn)
            eu_registry.import_eu_universities(conn)
        eu_registry.refresh_search_columns(conn)
        eu_registry.geocode_missing_coordinates(conn)
        conn.commit()
