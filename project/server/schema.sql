-- UniSup SQLite Schema (Dynamic Criteria + EU University Categories + Auth)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    password_salt TEXT NOT NULL,
    full_name TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL DEFAULT 'student',
    preferred_lang TEXT NOT NULL DEFAULT 'en',
    grade_avg REAL DEFAULT NULL,
    budget_max_eur REAL DEFAULT NULL,
    home_country TEXT DEFAULT '',
    home_city TEXT DEFAULT '',
    onboarding_answers_json TEXT NOT NULL DEFAULT '{}',
    university_id INTEGER DEFAULT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS auth_tokens (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS university_categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    description_en TEXT NOT NULL DEFAULT '',
    description_fr TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS universities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    country_code TEXT NOT NULL,
    city TEXT NOT NULL,
    category_id INTEGER NOT NULL,
    is_public INTEGER NOT NULL DEFAULT 1,
    acceptance_rate REAL NOT NULL DEFAULT 50.0,
    min_grade REAL NOT NULL DEFAULT 10.0,
    tuition_annual_eur REAL NOT NULL DEFAULT 0.0,
    website TEXT NOT NULL DEFAULT '',
    summary_en TEXT NOT NULL DEFAULT '',
    summary_fr TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    -- Added after the first release; db.init_db() also adds them to older databases
    -- (see UNIVERSITY_EXTRA_COLUMNS in db.py - keep both lists in sync).
    region TEXT NOT NULL DEFAULT '',
    lat REAL DEFAULT NULL,
    lon REAL DEFAULT NULL,
    source TEXT NOT NULL DEFAULT 'curated',
    external_id TEXT NOT NULL DEFAULT '',
    ror_id TEXT NOT NULL DEFAULT '',
    wikidata_id TEXT NOT NULL DEFAULT '',
    students INTEGER DEFAULT NULL,
    research_works INTEGER DEFAULT NULL,
    field_profile_json TEXT NOT NULL DEFAULT '{}',
    has_admission_data INTEGER NOT NULL DEFAULT 1,
    tuition_is_estimate INTEGER NOT NULL DEFAULT 0,
    sector_known INTEGER NOT NULL DEFAULT 1,
    city_norm TEXT NOT NULL DEFAULT '',
    search_text TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (category_id) REFERENCES university_categories(id)
);

CREATE TABLE IF NOT EXISTS exchange_agreements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id INTEGER NOT NULL,
    partner_name TEXT NOT NULL,
    partner_country TEXT NOT NULL,
    program_type TEXT NOT NULL DEFAULT 'Erasmus+',
    min_gpa REAL DEFAULT NULL,
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS career_outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id INTEGER NOT NULL,
    profession_en TEXT NOT NULL,
    profession_fr TEXT NOT NULL,
    sector TEXT NOT NULL DEFAULT '',
    company_name TEXT NOT NULL DEFAULT '',
    salary_start_eur REAL DEFAULT NULL,
    salary_5y_eur REAL DEFAULT NULL,
    employment_rate_6m REAL DEFAULT NULL,
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS criteria_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS criteria_definitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL,
    code TEXT NOT NULL UNIQUE,
    name_en TEXT NOT NULL,
    name_fr TEXT NOT NULL,
    description_en TEXT NOT NULL DEFAULT '',
    description_fr TEXT NOT NULL DEFAULT '',
    value_type TEXT NOT NULL CHECK (value_type IN ('numeric', 'boolean', 'enum', 'text')),
    unit TEXT NOT NULL DEFAULT '',
    min_val REAL DEFAULT NULL,
    max_val REAL DEFAULT NULL,
    enum_options_json TEXT NOT NULL DEFAULT '[]',
    default_weight REAL NOT NULL DEFAULT 1.0,
    higher_is_better INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (group_id) REFERENCES criteria_groups(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS university_criteria_values (
    university_id INTEGER NOT NULL,
    criterion_id INTEGER NOT NULL,
    num_value REAL DEFAULT NULL,
    bool_value INTEGER DEFAULT NULL,
    text_value TEXT DEFAULT NULL,
    PRIMARY KEY (university_id, criterion_id),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE,
    FOREIGN KEY (criterion_id) REFERENCES criteria_definitions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INTEGER NOT NULL,
    criterion_id INTEGER NOT NULL,
    target_num REAL DEFAULT NULL,
    target_bool INTEGER DEFAULT NULL,
    target_text TEXT DEFAULT NULL,
    weight REAL NOT NULL DEFAULT 1.0,
    min_bound REAL DEFAULT NULL,
    max_bound REAL DEFAULT NULL,
    PRIMARY KEY (user_id, criterion_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (criterion_id) REFERENCES criteria_definitions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ai_tutor_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    lang TEXT NOT NULL DEFAULT 'en',
    prompt_text TEXT NOT NULL,
    response_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS parcoursup_datasets (
    dataset_id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    records_count INTEGER NOT NULL DEFAULT 0,
    synced_count INTEGER NOT NULL DEFAULT 0,
    synced_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS parcoursup_formations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cod_aff_form TEXT NOT NULL,
    cod_uai TEXT NOT NULL,
    session TEXT NOT NULL DEFAULT '',
    university_id INTEGER DEFAULT NULL,
    institution_name TEXT NOT NULL,
    contrat_etab TEXT NOT NULL DEFAULT '',
    is_public INTEGER NOT NULL DEFAULT 1,
    fili TEXT NOT NULL DEFAULT '',
    select_form TEXT NOT NULL DEFAULT '',
    is_selective INTEGER NOT NULL DEFAULT 0,
    program_name TEXT NOT NULL,
    full_label TEXT NOT NULL DEFAULT '',
    form_label TEXT NOT NULL DEFAULT '',
    detail_label TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    department_code TEXT NOT NULL DEFAULT '',
    department_name TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    academy TEXT NOT NULL DEFAULT '',
    lat REAL DEFAULT NULL,
    lon REAL DEFAULT NULL,
    capacity INTEGER DEFAULT NULL,
    applicants_total INTEGER DEFAULT NULL,
    offers_total INTEGER DEFAULT NULL,
    accepted_total INTEGER DEFAULT NULL,
    access_rate REAL DEFAULT NULL,
    pct_women REAL DEFAULT NULL,
    pct_scholarship REAL DEFAULT NULL,
    pct_neobac REAL DEFAULT NULL,
    pct_no_mention REAL DEFAULT NULL,
    pct_mention_ab REAL DEFAULT NULL,
    pct_mention_b REAL DEFAULT NULL,
    pct_mention_tb REAL DEFAULT NULL,
    pct_mention_tbf REAL DEFAULT NULL,
    part_acces_gen REAL DEFAULT NULL,
    part_acces_tec REAL DEFAULT NULL,
    part_acces_pro REAL DEFAULT NULL,
    parcoursup_url TEXT NOT NULL DEFAULT '',
    paysage_id TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '{}',
    synced_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (cod_aff_form, session),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS parcoursup_cartography (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    gta TEXT NOT NULL,
    annee TEXT NOT NULL,
    etab_uai TEXT NOT NULL DEFAULT '',
    etab_nom TEXT NOT NULL DEFAULT '',
    university_id INTEGER DEFAULT NULL,
    commune TEXT NOT NULL DEFAULT '',
    departement TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    etab_url TEXT NOT NULL DEFAULT '',
    fiche_url TEXT NOT NULL DEFAULT '',
    has_internat INTEGER NOT NULL DEFAULT 0,
    has_apprentissage INTEGER NOT NULL DEFAULT 0,
    has_amg INTEGER NOT NULL DEFAULT 0,
    lat REAL DEFAULT NULL,
    lon REAL DEFAULT NULL,
    raw_json TEXT NOT NULL DEFAULT '{}',
    synced_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (gta, annee),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS parcoursup_apprenticeships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cod_aff_form TEXT NOT NULL,
    session TEXT NOT NULL,
    cod_uai TEXT NOT NULL DEFAULT '',
    university_id INTEGER DEFAULT NULL,
    institution_name TEXT NOT NULL DEFAULT '',
    program_name TEXT NOT NULL DEFAULT '',
    fili TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    department_name TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    capacity INTEGER DEFAULT NULL,
    applicants_total INTEGER DEFAULT NULL,
    offers_total INTEGER DEFAULT NULL,
    lat REAL DEFAULT NULL,
    lon REAL DEFAULT NULL,
    parcoursup_url TEXT NOT NULL DEFAULT '',
    raw_json TEXT NOT NULL DEFAULT '{}',
    synced_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (cod_aff_form, session),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS parcoursup_specialties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    annee_du_bac TEXT NOT NULL,
    doublette TEXT NOT NULL,
    regroupement TEXT NOT NULL DEFAULT '',
    formation TEXT NOT NULL DEFAULT '',
    libelle_complet TEXT NOT NULL DEFAULT '',
    voeux INTEGER DEFAULT NULL,
    propositions INTEGER DEFAULT NULL,
    acceptations INTEGER DEFAULT NULL,
    raw_json TEXT NOT NULL DEFAULT '{}',
    synced_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (annee_du_bac, doublette, libelle_complet)
);

CREATE INDEX IF NOT EXISTS idx_universities_country ON universities(country_code);
CREATE INDEX IF NOT EXISTS idx_universities_category ON universities(category_id);
CREATE INDEX IF NOT EXISTS idx_criteria_group ON criteria_definitions(group_id);
CREATE INDEX IF NOT EXISTS idx_ucv_criterion ON university_criteria_values(criterion_id);
CREATE INDEX IF NOT EXISTS idx_psup_uai ON parcoursup_formations(cod_uai);
CREATE INDEX IF NOT EXISTS idx_psup_session ON parcoursup_formations(session);
CREATE INDEX IF NOT EXISTS idx_psup_uni ON parcoursup_formations(university_id);
CREATE INDEX IF NOT EXISTS idx_psup_city ON parcoursup_formations(city);
CREATE INDEX IF NOT EXISTS idx_psup_fili ON parcoursup_formations(fili);
CREATE INDEX IF NOT EXISTS idx_psup_dep ON parcoursup_formations(department_code);
CREATE INDEX IF NOT EXISTS idx_psup_carto_uai ON parcoursup_cartography(etab_uai);
CREATE INDEX IF NOT EXISTS idx_psup_carto_uni ON parcoursup_cartography(university_id);
CREATE INDEX IF NOT EXISTS idx_psup_carto_city ON parcoursup_cartography(commune);
CREATE INDEX IF NOT EXISTS idx_psup_app_uai ON parcoursup_apprenticeships(cod_uai);
CREATE INDEX IF NOT EXISTS idx_psup_app_uni ON parcoursup_apprenticeships(university_id);
CREATE INDEX IF NOT EXISTS idx_psup_app_city ON parcoursup_apprenticeships(city);
CREATE INDEX IF NOT EXISTS idx_psup_spec_doublette ON parcoursup_specialties(doublette);
CREATE INDEX IF NOT EXISTS idx_psup_spec_formation ON parcoursup_specialties(formation);

-- A student's application to a university. Creating or reviving one is the student's consent to
-- share their profile with that university's school accounts; withdrawing it revokes that access.
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    university_id INTEGER NOT NULL,
    program TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'applied' CHECK (status IN ('applied', 'accepted', 'rejected', 'withdrawn')),
    consent_at TEXT NOT NULL DEFAULT (datetime('now')),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (student_id, university_id),
    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS message_threads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (university_id, student_id),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id INTEGER NOT NULL,
    sender_id INTEGER NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    read_at TEXT DEFAULT NULL,
    FOREIGN KEY (thread_id) REFERENCES message_threads(id) ON DELETE CASCADE,
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_applications_university ON applications(university_id, status);
CREATE INDEX IF NOT EXISTS idx_threads_student ON message_threads(student_id);
CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id, id);
CREATE INDEX IF NOT EXISTS idx_messages_unread ON messages(thread_id, sender_id, read_at);

CREATE TABLE IF NOT EXISTS forbidden_words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'profanity',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_forbidden_words_category ON forbidden_words(category);

-- Paid placement ("Sponsorisé" slots above the normal results; the ranking itself is never changed).
-- Payment is simulated for now: payment_ref is 'SIMULATED-…' and no card data is collected.
CREATE TABLE IF NOT EXISTS sponsorships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id INTEGER NOT NULL,
    plan TEXT NOT NULL,
    price_eur INTEGER NOT NULL,
    starts_at TEXT NOT NULL DEFAULT (datetime('now')),
    ends_at TEXT NOT NULL,
    payment_ref TEXT NOT NULL DEFAULT '',
    created_by INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_sponsorships_window ON sponsorships(university_id, ends_at);

-- Displays and clicks of sponsored slots, for the school's own statistics (no student id kept).
CREATE TABLE IF NOT EXISTS sponsor_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    university_id INTEGER NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('impression', 'click')),
    context TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sponsor_events_uni ON sponsor_events(university_id, kind, created_at);

CREATE TABLE IF NOT EXISTS wishlists (
    user_id INTEGER NOT NULL,
    university_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, university_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (university_id) REFERENCES universities(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_wishlists_user ON wishlists(user_id, created_at DESC);
