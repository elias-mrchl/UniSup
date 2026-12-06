from contextlib import contextmanager
import sqlite3
from pathlib import Path
from typing import Iterator, Optional

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "financements_universites_europe.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"


@contextmanager
def get_connection(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Path = DB_PATH, schema_path: Path = SCHEMA_PATH) -> None:
    schema_sql = schema_path.read_text(encoding="utf-8")
    with get_connection(db_path) as conn:
        conn.executescript(schema_sql)


def upsert_pays(
    conn: sqlite3.Connection,
    nom_pays: str,
    membre_ue_eee: bool,
    cout_vie_mensuel_estime: Optional[int],
) -> int:
    conn.execute(
        """
        INSERT INTO pays (nom_pays, membre_ue_eee, cout_vie_mensuel_estime)
        VALUES (?, ?, ?)
        ON CONFLICT(nom_pays) DO UPDATE SET
            membre_ue_eee = excluded.membre_ue_eee,
            cout_vie_mensuel_estime = excluded.cout_vie_mensuel_estime
        """,
        (nom_pays, int(membre_ue_eee), cout_vie_mensuel_estime),
    )
    row = conn.execute(
        "SELECT id FROM pays WHERE nom_pays = ?", (nom_pays,)
    ).fetchone()
    return int(row[0])


def upsert_etablissement(
    conn: sqlite3.Connection,
    pays_id: int,
    nom_etablissement: str,
    type_etablissement: str,
    frais_scolarite_ue_annuel: Optional[float],
    url_officielle: str,
) -> int:
    conn.execute(
        """
        INSERT INTO etablissements (
            pays_id, nom_etablissement, type_etablissement,
            frais_scolarite_ue_annuel, url_officielle
        )
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(url_officielle) DO UPDATE SET
            pays_id = excluded.pays_id,
            nom_etablissement = excluded.nom_etablissement,
            type_etablissement = excluded.type_etablissement,
            frais_scolarite_ue_annuel = excluded.frais_scolarite_ue_annuel
        """,
        (
            pays_id,
            nom_etablissement,
            type_etablissement,
            frais_scolarite_ue_annuel,
            url_officielle,
        ),
    )
    row = conn.execute(
        "SELECT id FROM etablissements WHERE url_officielle = ?",
        (url_officielle,),
    ).fetchone()
    return int(row[0])


def upsert_dispositif(
    conn: sqlite3.Connection,
    etablissement_id: int,
    niveau_aide: str,
    nom_dispositif: str,
    categorie_aide: str,
    montant_estime: Optional[str],
    criteres_eligibilite: Optional[str],
    cumulable: Optional[str],
    url_source: Optional[str],
    date_maj: str,
) -> None:
    conn.execute(
        """
        INSERT INTO dispositifs_financement (
            etablissement_id, niveau_aide, nom_dispositif, categorie_aide,
            montant_estime, criteres_eligibilite, cumulable, url_source, date_maj
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(etablissement_id, nom_dispositif) DO UPDATE SET
            niveau_aide = excluded.niveau_aide,
            categorie_aide = excluded.categorie_aide,
            montant_estime = excluded.montant_estime,
            criteres_eligibilite = excluded.criteres_eligibilite,
            cumulable = excluded.cumulable,
            url_source = excluded.url_source,
            date_maj = excluded.date_maj
        """,
        (
            etablissement_id,
            niveau_aide,
            nom_dispositif,
            categorie_aide,
            montant_estime,
            criteres_eligibilite,
            cumulable,
            url_source,
            date_maj,
        ),
    )


if __name__ == "__main__":
    init_db()
    print(f"Base initialisée : {DB_PATH}")
