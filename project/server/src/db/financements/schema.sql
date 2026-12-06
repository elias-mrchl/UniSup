PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS pays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_pays TEXT NOT NULL UNIQUE,
    membre_ue_eee BOOLEAN NOT NULL,
    cout_vie_mensuel_estime INTEGER
);

CREATE TABLE IF NOT EXISTS etablissements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pays_id INTEGER NOT NULL,
    nom_etablissement TEXT NOT NULL,
    type_etablissement TEXT NOT NULL CHECK (type_etablissement IN ('Public', 'Privé')),
    frais_scolarite_ue_annuel REAL,
    url_officielle TEXT NOT NULL UNIQUE,
    FOREIGN KEY (pays_id) REFERENCES pays(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dispositifs_financement (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    etablissement_id INTEGER NOT NULL,
    niveau_aide TEXT NOT NULL CHECK (niveau_aide IN ('Européen', 'National', 'Établissement')),
    nom_dispositif TEXT NOT NULL,
    categorie_aide TEXT NOT NULL CHECK (
        categorie_aide IN (
            'Bourse sur critères sociaux',
            'Bourse au mérite',
            'Exonération de frais',
            'Prêt garanti',
            'Mobilité',
            'Alternance'
        )
    ),
    montant_estime TEXT,
    criteres_eligibilite TEXT,
    cumulable TEXT CHECK (cumulable IN ('Oui', 'Non', 'Partiel')),
    url_source TEXT,
    date_maj DATE,
    UNIQUE (etablissement_id, nom_dispositif),
    FOREIGN KEY (etablissement_id) REFERENCES etablissements(id) ON DELETE CASCADE
);
