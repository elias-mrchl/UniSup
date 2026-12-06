"""Idempotent initial seed data for university categories and dynamic criteria."""

import json
import sqlite3

UNIVERSITY_CATEGORIES = [
    (
        "public_university",
        "Public University",
        "Université publique",
        "State-funded comprehensive higher-education and research university.",
        "Université publique pluridisciplinaire financée par l'État.",
    ),
    (
        "private_university",
        "Private University",
        "Université privée",
        "Independent or non-profit private university.",
        "Établissement universitaire privé indépendant ou à but non lucratif.",
    ),
    (
        "grande_ecole",
        "Grande École / Selective School",
        "Grande École / École sélective",
        "Highly selective specialized higher-education institution.",
        "Établissement d'enseignement supérieur très sélectif sur concours ou dossier.",
    ),
    (
        "applied_sciences",
        "University of Applied Sciences / IUT / Polytechnic",
        "Université de sciences appliquées / IUT / Polytechnique",
        "Practice-oriented higher education (Fachhochschule, Hogeschool, IUT).",
        "Formation supérieure professionnalisante axée sur la pratique.",
    ),
    (
        "engineering_school",
        "Engineering School",
        "École d'ingénieurs",
        "Accredited school delivering engineering degrees (CTI / EUR-ACE).",
        "École accréditée délivrant un diplôme d'ingénieur reconnu.",
    ),
    (
        "business_school",
        "Business & Management School",
        "École de commerce et de management",
        "Dedicated institution for management, finance, and entrepreneurship.",
        "Établissement dédié au management, à la finance et à l'entrepreneuriat.",
    ),
    (
        "art_conservatory",
        "Art, Design, Architecture & Conservatory",
        "École d'art, design, architecture et conservatoire",
        "Creative arts, design, architecture, film, and music institutions.",
        "Écoles supérieures d'art, design, architecture, cinéma et musique.",
    ),
    (
        "medical_health",
        "Medical & Health Sciences School",
        "Faculté de médecine et sciences de la santé",
        "Medicine, pharmacy, dentistry, nursing, and allied health schools.",
        "Formations médicales, pharmaceutiques, paramédicales et de santé.",
    ),
    (
        "vocational_alternance",
        "Vocational & Apprenticeship Center (CFA / Dual)",
        "Centre de formation professionnelle / Alternance (CFA)",
        "Work-study and dual vocational higher-education centers.",
        "Établissements spécialisés dans l'alternance et la formation professionnelle.",
    ),
    (
        "research_institute",
        "Research Institute / Doctoral School",
        "Institut de recherche / École doctorale",
        "Advanced research-intensive institutions and doctoral centers.",
        "Instituts spécialisés orientés vers la recherche fondamentale et appliquée.",
    ),
    (
        "open_online",
        "Open & Distance University",
        "Université ouverte et à distance",
        "Accredited remote, hybrid, and lifelong-learning universities.",
        "Universités accréditées proposant des cursus à distance ou hybrides.",
    ),
    (
        "law_political",
        "Law, Political Science & Public Affairs (IEP)",
        "Sciences politiques, Droit & Administration (IEP)",
        "Institutes of political studies, law faculties, and public-administration schools.",
        "Instituts d'études politiques (Sciences Po / IEP), facultés de droit et administration.",
    ),
    (
        "teacher_education",
        "Education & Teacher Training (INSPE)",
        "Éducation, Enseignement & INSPE",
        "Schools of education, pedagogy, and teacher certification.",
        "Instituts nationaux supérieurs du professorat et de l'éducation.",
    ),
    (
        "agricultural_vet",
        "Agronomy, Environment & Veterinary School",
        "École d'agronomie, environnement & vétérinaire",
        "Agricultural sciences, forestry, food engineering, and veterinary institutes.",
        "Écoles d'ingénieurs agronomes, sciences du vivant et écoles vétérinaires.",
    ),
    (
        "hospitality_tourism",
        "Hospitality, Culinary & Tourism School",
        "École hôtelière, gastronomie & tourisme",
        "Hotel management, culinary arts, and international tourism schools.",
        "Écoles de management hôtelier, arts culinaires et tourisme.",
    ),
    (
        "social_work",
        "Social Work & Humanities Institute (EFTS)",
        "Institut du travail social & humanités (EFTS)",
        "Social work, specialized education, and community care institutes.",
        "Établissements de formation en travail social et accompagnement éducatif.",
    ),
    (
        "journalism_media",
        "Journalism, Communication & Film School",
        "École de journalisme, communication & audiovisuel",
        "Accredited journalism, media production, and communication schools.",
        "Écoles reconnues de journalisme, communication, cinéma et médias.",
    ),
    (
        "sports_staps",
        "Sports Sciences & Coaching Institute (STAPS)",
        "Sciences du sport & STAPS",
        "Sports science faculties, athletic training, and physical-education schools.",
        "UFR STAPS, management du sport et centres d'entraînement sportif.",
    ),
    # Appended last so existing category ids never change. Used for universities whose
    # public/private status is not published (most of the EU register).
    (
        "general_university",
        "University (sector not specified)",
        "Université (secteur non précisé)",
        "Comprehensive university whose public or private status is not published.",
        "Université pluridisciplinaire dont le statut public ou privé n'est pas publié.",
    ),
]

CRITERIA_GROUPS = [
    ("A", "Finances & Aid", "Financement & Aides", 1),
    ("B", "Future Career & ROI", "Carrière & Retour sur Investissement", 2),
    ("C", "Academics & Program Structure", "Études & Pédagogie", 3),
    ("D", "International & Mobility", "International & Mobilité", 4),
    ("E", "Admissions & Academic Environment", "Admissions & Cadre Académique", 5),
    ("F", "Location & Distance", "Localisation & Distance", 6),
    ("G", "Housing & Daily Logistics", "Logement & Vie Quotidienne", 7),
    ("H", "Campus, Facilities & Student Life", "Campus & Vie Étudiante", 8),
]


def _c(
    group,
    code,
    name_en,
    name_fr,
    value_type,
    unit="",
    min_val=None,
    max_val=None,
    higher_is_better=0,
    enum_opts=None,
    weight=1.0,
):
    return (
        group,
        code,
        name_en,
        name_fr,
        value_type,
        unit,
        min_val,
        max_val,
        json.dumps(enum_opts or []),
        weight,
        higher_is_better,
    )


INITIAL_CRITERIA = [
    # A. Finances & Aid
    _c("A", "tuition_annual_eur", "Annual tuition fees", "Frais de scolarité annuels", "numeric", "EUR", 0, 50000, -1, weight=1.5),
    _c("A", "tuition_total_eur", "Total degree tuition fees", "Frais de scolarité totaux du diplôme", "numeric", "EUR", 0, 200000, -1),
    _c("A", "hidden_academic_fees_eur", "Hidden academic fees (labs, retakes, registration)", "Frais académiques cachés (labos, rattrapages, inscription)", "numeric", "EUR", 0, 5000, -1),
    _c("A", "total_annual_budget_eur", "Total annual budget (tuition + living)", "Budget annuel total (scolarité + vie)", "numeric", "EUR", 0, 60000, -1, weight=1.5),
    _c("A", "parents_income_aid_threshold_eur", "Parents' salary threshold for need-based grants", "Plafond de revenus parentaux pour bourses sur critères sociaux", "numeric", "EUR", 0, 150000, 1),
    _c("A", "merit_scholarships_available", "Merit-based scholarships (grades, sports, arts)", "Bourses au mérite (notes, sport, arts)", "boolean"),
    _c("A", "student_loan_support_score", "Student loan favorable terms & partnerships", "Prêts étudiants et partenariats bancaires avantageux", "numeric", "1-10", 1, 10, 1),
    _c("A", "part_time_work_availability", "Student salary & on-campus/part-time job availability", "Emplois étudiants et jobs sur le campus", "numeric", "1-10", 1, 10, 1),
    _c("A", "alternance_available", "Work-study / apprenticeship tracks (alternance)", "Parcours en alternance / apprentissage", "boolean"),
    _c("A", "extra_year_cost_eur", "Cost of exceeding standard study duration", "Coût en cas de redoublement ou semestre supplémentaire", "numeric", "EUR", 0, 30000, -1),
    _c("A", "emergency_hardship_funds", "Financial emergency / hardship funds", "Fonds d'aide financière d'urgence", "boolean"),
    # B. Future Career & ROI
    _c("B", "wanted_salary_start_eur", "Expected median starting salary", "Salaire médian attendu en début de carrière", "numeric", "EUR/yr", 15000, 150000, 1, weight=1.3),
    _c("B", "expected_salary_10y_eur", "5-10 year salary trajectory", "Trajectoire salariale à 5-10 ans", "numeric", "EUR/yr", 20000, 250000, 1),
    _c("B", "roi_score", "Return on Investment (cost vs. first-year salary)", "Retour sur investissement (coût vs 1er salaire)", "numeric", "1-10", 1, 10, 1, weight=1.2),
    _c("B", "industry_alignment_type", "Profession type & industry alignment", "Type de métier et alignement sectoriel", "enum", "", None, None, 0, ["prestige_driven", "skill_portfolio_driven", "research_academic", "balanced"]),
    _c("B", "graduate_employment_rate_pct", "Graduate employment rate (6-12 months)", "Taux d'insertion professionnelle (6-12 mois)", "numeric", "%", 0, 100, 1, weight=1.3),
    _c("B", "mandatory_internships_score", "Mandatory internships / co-op placements & support", "Stages obligatoires et accompagnement rémunéré", "numeric", "1-10", 1, 10, 1),
    _c("B", "alumni_network_score", "Alumni network strength & mentorship", "Force du réseau alumni et mentorat", "numeric", "1-10", 1, 10, 1),
    _c("B", "on_campus_recruiting_score", "On-campus recruiting & company fairs", "Recrutement sur le campus et forums entreprises", "numeric", "1-10", 1, 10, 1),
    _c("B", "career_services_score", "Career services quality (CV, interviews, job boards)", "Qualité du service carrière (CV, entretiens, offres)", "numeric", "1-10", 1, 10, 1),
    _c("B", "entrepreneurship_support_score", "Entrepreneurship support (incubators, funding, IP)", "Soutien à l'entrepreneuriat (incubateurs, fonds, PI)", "numeric", "1-10", 1, 10, 1),
    _c("B", "further_study_pathway_pct", "Pathways to further study (Master's/PhD/Med/Law)", "Poursuite d'études (Master, Doctorat, Médecine, Droit)", "numeric", "%", 0, 100, 1),
    # C. Academics & Program Structure
    _c("C", "curriculum_elective_flexibility", "Curriculum & elective freedom", "Liberté de choix de modules et électifs", "numeric", "1-10", 1, 10, 1),
    _c("C", "teaching_style", "Teaching style", "Style d'enseignement", "enum", "", None, None, 0, ["theoretical_lecture", "hands_on_project", "flipped_hybrid"]),
    _c("C", "assessment_method", "Assessment methods", "Modalités d'évaluation", "enum", "", None, None, 0, ["final_exams", "continuous_projects", "mixed"]),
    _c("C", "program_duration_years", "Program duration", "Durée du cursus", "numeric", "years", 2, 7, 0),
    _c("C", "interdisciplinary_flexibility", "Double majors, minors & interdisciplinary options", "Doubles licences, mineures et interdisciplinarité", "boolean"),
    _c("C", "credit_transfer_flexibility", "Credit transfer & reorientation policies (ECTS/AP/IB)", "Transfert de crédits (ECTS/équivalences/réorientation)", "numeric", "1-10", 1, 10, 1),
    _c("C", "instruction_language", "Language of instruction", "Langue d'enseignement", "enum", "", None, None, 0, ["local_only", "english_taught", "bilingual"]),
    _c("C", "official_accreditation", "Official state & industry accreditation", "Accréditation d'État et reconnaissance officielle", "boolean"),
    _c("C", "subject_ranking_score", "Subject-specific ranking & reputation", "Classement disciplinaire et réputation", "numeric", "1-100", 1, 100, 1),
    _c("C", "undergrad_research_opportunities", "Undergraduate research opportunities (labs/papers)", "Opportunités de recherche dès le premier cycle", "boolean"),
    # D. International & Mobility
    _c("D", "erasmus_bilateral_partners_count", "Erasmus+ & bilateral exchange partners count", "Nombre de partenaires Erasmus+ et bilatéraux", "numeric", "partners", 0, 500, 1),
    _c("D", "partner_university_quality", "Partner university quality & destinations", "Qualité des universités partenaires et destinations", "numeric", "1-10", 1, 10, 1),
    _c("D", "exchange_competitiveness_min_gpa", "Exchange spot competitiveness (min GPA/20)", "Sélectivité des départs en échange (moyenne/20 min)", "numeric", "grade/20", 0, 20, -1),
    _c("D", "double_degree_international", "Double-degree international programs", "Doubles diplômes internationaux", "boolean"),
    _c("D", "mandatory_study_abroad", "Mandatory study abroad semester", "Semestre obligatoire à l'étranger", "boolean"),
    _c("D", "international_student_ratio_pct", "International student ratio & diversity", "Part d'étudiants internationaux et diversité", "numeric", "%", 0, 100, 1),
    _c("D", "language_learning_support", "Language learning support (courses, tandem, certs)", "Apprentissage des langues (cours gratuits, tandem)", "boolean"),
    # E. Admissions & Academic Environment
    _c("E", "acceptance_rate_pct", "Admission selectivity & acceptance rate", "Sélectivité et taux d'admission", "numeric", "%", 1, 100, 1),
    _c("E", "entry_requirement_type", "Entry requirements", "Critères d'entrée", "enum", "", None, None, 0, ["grades_only", "exam_required", "interview_portfolio", "open_admission"]),
    _c("E", "typical_class_size", "Typical class size", "Taille moyenne des classes / promotions", "numeric", "students", 10, 600, -1),
    _c("E", "faculty_student_ratio_score", "Faculty-to-student ratio & professor accessibility", "Encadrement enseignant et accessibilité des professeurs", "numeric", "1-10", 1, 10, 1),
    _c("E", "weekly_workload_hours", "Academic rigor & weekly contact hours", "Charge de travail et heures de cours hebdomadaires", "numeric", "hrs/wk", 10, 60, 0),
    _c("E", "first_year_retention_pct", "First-to-second-year retention rate", "Taux de réussite et passage en 2e année", "numeric", "%", 0, 100, 1),
    _c("E", "grading_curve_leniency", "Grading curve (1=strict deflation, 10=generous)", "Politique de notation (1=sévère, 10=généreuse)", "numeric", "1-10", 1, 10, 0),
    _c("E", "flexible_attendance_recorded", "Recorded lectures & flexible attendance", "Cours enregistrés et assiduité flexible", "boolean"),
    # F. Location & Distance
    _c("F", "max_commute_distance_km", "Maximum distance / commute from home", "Distance maximale / trajet depuis le domicile", "numeric", "km", 0, 3000, -1),
    _c("F", "transport_links_score", "Transport links (high-speed rail, airport, bus)", "Liaisons de transport (TGV, aéroport, bus)", "numeric", "1-10", 1, 10, 1),
    _c("F", "local_transit_quality_score", "Local public transit & student transit pass", "Transports en commun locaux et tarif étudiant", "numeric", "1-10", 1, 10, 1),
    _c("F", "city_size_vibe", "City size & vibe", "Taille et ambiance de la ville", "enum", "", None, None, 0, ["major_metropolis", "mid_student_town", "rural_campus"]),
    _c("F", "local_cost_of_living_eur", "Local monthly cost of living", "Coût de la vie mensuel local (loyer, repas)", "numeric", "EUR/mo", 300, 3000, -1),
    _c("F", "local_job_market_score", "Local job market & proximity to industry hubs", "Dynamisme économique local et bassins d'emploi", "numeric", "1-10", 1, 10, 1),
    _c("F", "climate_sunlight_score", "Climate, sunlight hours & weather comfort", "Climat, ensoleillement et confort météo", "numeric", "1-10", 1, 10, 1),
    _c("F", "safety_walkability_score", "Local safety, walkability & bikeability", "Sécurité locale, marche et pistes cyclables", "numeric", "1-10", 1, 10, 1),
    # G. Housing & Daily Logistics
    _c("G", "on_campus_housing_guaranteed", "On-campus dorm / residence hall availability", "Disponibilité de logements sur le campus / CROUS", "boolean"),
    _c("G", "off_campus_rental_ease", "Off-campus rental market ease", "Facilité à trouver un logement privé / colocation", "numeric", "1-10", 1, 10, 1),
    _c("G", "catered_meal_plan_available", "Catered housing & campus meal plans", "Restauration universitaire et formules repas", "boolean"),
    _c("G", "housing_proximity_minutes", "Housing-to-campus commute time", "Temps de trajet logement-amphithéâtre", "numeric", "min", 1, 90, -1),
    _c("G", "essentials_proximity_score", "Proximity to essentials (groceries, health, rail)", "Proximité des services essentiels (commerces, gare)", "numeric", "1-10", 1, 10, 1),
    # H. Campus, Facilities & Student Life
    _c("H", "campus_layout_type", "Campus layout", "Configuration du campus", "enum", "", None, None, 0, ["self_contained_green", "city_center_scattered", "hybrid"]),
    _c("H", "department_facilities_score", "Department labs, workshops & specialized tools", "Équipements pédagogiques, labos et ateliers", "numeric", "1-10", 1, 10, 1),
    _c("H", "library_study_24_7", "Library capacity & 24/7 study spaces", "Bibliothèque et espaces de travail 24/7", "boolean"),
    _c("H", "campus_it_wifi_score", "Campus Wi-Fi, IT & computer labs", "Wi-Fi campus, infrastructure IT et salles info", "numeric", "1-10", 1, 10, 1),
    _c("H", "sports_facilities_score", "Sports & recreation facilities", "Infrastructures sportives et loisirs", "numeric", "1-10", 1, 10, 1),
    _c("H", "student_clubs_score", "Student clubs, associations & societies", "Vie associative, clubs et sociétés étudiantes", "numeric", "1-10", 1, 10, 1),
    _c("H", "social_scene_intensity", "Social scene & nightlife vs. quiet academic", "Vie sociale et nocturne (1=calme, 10=très animée)", "numeric", "1-10", 1, 10, 0),
    _c("H", "student_union_strength", "Student union strength & governance", "Représentation syndicale et gouvernance étudiante", "numeric", "1-10", 1, 10, 1),
    _c("H", "health_mental_services_score", "Health, dental & mental health counseling", "Services de santé et soutien psychologique", "numeric", "1-10", 1, 10, 1),
    _c("H", "disability_neurodiversity_support", "Disability & neurodiversity accommodations", "Aménagements handicap et neurodiversité", "boolean"),
    _c("H", "student_satisfaction_score", "Alumni & current student satisfaction", "Satisfaction des étudiants et diplômés", "numeric", "1-10", 1, 10, 1, weight=1.2),
]


def seed_initial_metadata(conn: sqlite3.Connection) -> None:
    """Seed all university categories and initial dynamic criteria idempotently."""
    conn.executemany(
        """
        INSERT OR IGNORE INTO university_categories
            (code, name_en, name_fr, description_en, description_fr)
        VALUES (?, ?, ?, ?, ?)
        """,
        UNIVERSITY_CATEGORIES,
    )
    conn.executemany(
        """
        INSERT OR IGNORE INTO criteria_groups
            (code, name_en, name_fr, sort_order)
        VALUES (?, ?, ?, ?)
        """,
        CRITERIA_GROUPS,
    )
    group_map = {
        row["code"]: row["id"]
        for row in conn.execute("SELECT id, code FROM criteria_groups").fetchall()
    }
    for item in INITIAL_CRITERIA:
        (
            group_code,
            code,
            name_en,
            name_fr,
            value_type,
            unit,
            min_val,
            max_val,
            enum_opts_json,
            weight,
            higher_is_better,
        ) = item
        conn.execute(
            """
            INSERT OR IGNORE INTO criteria_definitions
                (group_id, code, name_en, name_fr, value_type, unit,
                 min_val, max_val, enum_options_json, default_weight, higher_is_better)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                group_map[group_code],
                code,
                name_en,
                name_fr,
                value_type,
                unit,
                min_val,
                max_val,
                enum_opts_json,
                weight,
                higher_is_better,
            ),
        )


def seed_demo_universities(conn: sqlite3.Connection) -> None:
    """Seed sample European universities when the universities table is empty."""
    count = conn.execute("SELECT COUNT(*) FROM universities").fetchone()[0]
    if count > 0:
        seed_demo_university_criteria(conn)
        return
    cat_map = {
        row["code"]: row["id"]
        for row in conn.execute("SELECT id, code FROM university_categories").fetchall()
    }
    seed_universities = [
        ("sorbonne-universite", "Sorbonne University", "Sorbonne Université", "FR", "Paris", "public_university", 1, 35.0, 14.0, 170.0, "https://www.sorbonne-universite.fr", "Leading French research university in sciences, medicine, and humanities.", "Université de recherche majeure en sciences, médecine et humanités."),
        ("paris-saclay", "Université Paris-Saclay", "Université Paris-Saclay", "FR", "Gif-sur-Yvette", "public_university", 1, 28.0, 15.0, 170.0, "https://www.universite-paris-saclay.fr", "Top-ranked French science and engineering research university.", "Université d'excellence en sciences, ingénierie et mathématiques."),
        ("ecole-polytechnique", "École Polytechnique", "École Polytechnique", "FR", "Palaiseau", "grande_ecole", 1, 8.0, 17.5, 12000.0, "https://www.polytechnique.edu", "Premier French engineering Grande École.", "Grande École d'ingénieurs française de premier plan."),
        ("sciences-po-paris", "Sciences Po Paris", "Sciences Po Paris", "FR", "Paris", "law_political", 1, 12.0, 16.0, 14500.0, "https://www.sciencespo.fr", "Selective university for political science, law, and economics.", "Institut d'études politiques sélectif en sciences sociales et droit."),
        ("universite-claude-bernard-lyon-1", "Claude Bernard University Lyon 1", "Université Claude Bernard Lyon 1", "FR", "Lyon", "public_university", 1, 48.0, 12.5, 170.0, "https://www.univ-lyon1.fr", "Public university specializing in science, health, and sports.", "Université publique spécialisée en sciences, santé et STAPS."),
        ("insa-lyon", "INSA Lyon", "INSA Lyon", "FR", "Lyon", "engineering_school", 1, 18.0, 15.5, 601.0, "https://www.insa-lyon.fr", "Leading five-year public engineering school in France.", "Grande École publique d'ingénieurs en 5 ans."),
        ("eth-zurich", "ETH Zürich", "ETH Zürich", "CH", "Zürich", "public_university", 1, 27.0, 16.5, 1500.0, "https://ethz.ch", "World-leading science and technology university in Switzerland.", "Université suisse de référence mondiale en sciences et technologies."),
        ("tu-munich", "Technical University of Munich", "Université Technique de Munich", "DE", "Munich", "public_university", 1, 32.0, 14.5, 300.0, "https://www.tum.de", "Top German technical university with strong industry ties.", "Grande université technique allemande reconnue en ingénierie."),
        ("tu-delft", "Delft University of Technology", "Université de Technologie de Delft", "NL", "Delft", "public_university", 1, 38.0, 14.0, 2530.0, "https://www.tudelft.nl", "Leading Dutch engineering and design university.", "Université néerlandaise majeure en ingénierie et architecture."),
        ("ku-leuven", "KU Leuven", "KU Leuven", "BE", "Leuven", "public_university", 1, 45.0, 13.5, 1116.0, "https://www.kuleuven.be", "Historic Belgian research university with broad English programs.", "Université belge historique proposant de nombreux cursus en anglais."),
    ]
    for (
        slug,
        name_en,
        name_fr,
        country_code,
        city,
        cat_code,
        is_public,
        acceptance_rate,
        min_grade,
        tuition_annual_eur,
        website,
        summary_en,
        summary_fr,
    ) in seed_universities:
        cat_id = cat_map.get(cat_code)
        if not cat_id:
            continue
        conn.execute(
            """
            INSERT OR IGNORE INTO universities
                (slug, name_en, name_fr, country_code, city, category_id,
                 is_public, acceptance_rate, min_grade, tuition_annual_eur,
                 website, summary_en, summary_fr)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                slug,
                name_en,
                name_fr,
                country_code,
                city,
                cat_id,
                is_public,
                acceptance_rate,
                min_grade,
                tuition_annual_eur,
                website,
                summary_en,
                summary_fr,
            ),
        )
    # Databases seeded by older versions filed these two under "grande_ecole".
    for slug, old_code, new_code in (
        ("sciences-po-paris", "grande_ecole", "law_political"),
        ("insa-lyon", "grande_ecole", "engineering_school"),
    ):
        if cat_map.get(old_code) and cat_map.get(new_code):
            conn.execute(
                "UPDATE universities SET category_id = ? WHERE slug = ? AND category_id = ?",
                (cat_map[new_code], slug, cat_map[old_code]),
            )
    seed_demo_university_criteria(conn)


def seed_demo_university_criteria(conn: sqlite3.Connection) -> None:
    """Populate realistic dynamic criteria values for the seeded EU demo universities."""
    defs = {
        r["code"]: (int(r["id"]), r["value_type"])
        for r in conn.execute("SELECT id, code, value_type FROM criteria_definitions").fetchall()
    }
    demo_profiles = {
        "sorbonne-universite": {
            "tuition_annual_eur": 170, "total_annual_budget_eur": 13500, "local_cost_of_living_eur": 1150,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 8,
            "wanted_salary_start_eur": 36000, "graduate_employment_rate_pct": 88, "mandatory_internships_score": 7,
            "alumni_network_score": 8, "on_campus_recruiting_score": 7, "further_study_pathway_pct": 85,
            "teaching_style": "theoretical_lecture", "assessment_method": "final_exams", "instruction_language": "bilingual",
            "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 320,
            "double_degree_international": True, "international_student_ratio_pct": 21, "language_learning_support": True,
            "acceptance_rate_pct": 35, "typical_class_size": 180, "faculty_student_ratio_score": 6,
            "city_size_vibe": "major_metropolis", "transport_links_score": 10, "local_transit_quality_score": 10,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 8,
            "sports_facilities_score": 8, "student_clubs_score": 8, "social_scene_intensity": 8,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 8,
        },
        "paris-saclay": {
            "tuition_annual_eur": 170, "total_annual_budget_eur": 11500, "local_cost_of_living_eur": 950,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 7,
            "wanted_salary_start_eur": 41000, "graduate_employment_rate_pct": 92, "mandatory_internships_score": 8,
            "alumni_network_score": 8, "on_campus_recruiting_score": 8, "further_study_pathway_pct": 90,
            "teaching_style": "flipped_hybrid", "assessment_method": "mixed", "instruction_language": "bilingual",
            "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 260,
            "double_degree_international": True, "international_student_ratio_pct": 24, "language_learning_support": True,
            "acceptance_rate_pct": 28, "typical_class_size": 90, "faculty_student_ratio_score": 8,
            "city_size_vibe": "rural_campus", "transport_links_score": 8, "local_transit_quality_score": 7,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 9,
            "sports_facilities_score": 8, "student_clubs_score": 8, "social_scene_intensity": 6,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 8,
        },
        "ecole-polytechnique": {
            "tuition_annual_eur": 12000, "total_annual_budget_eur": 22000, "local_cost_of_living_eur": 950,
            "merit_scholarships_available": True, "alternance_available": False, "part_time_work_availability": 6,
            "wanted_salary_start_eur": 58000, "graduate_employment_rate_pct": 98, "mandatory_internships_score": 10,
            "alumni_network_score": 10, "on_campus_recruiting_score": 10, "entrepreneurship_support_score": 10,
            "further_study_pathway_pct": 92, "teaching_style": "hands_on_project", "assessment_method": "mixed",
            "instruction_language": "bilingual", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 140,
            "double_degree_international": True, "international_student_ratio_pct": 38, "language_learning_support": True,
            "acceptance_rate_pct": 8, "typical_class_size": 30, "faculty_student_ratio_score": 10,
            "city_size_vibe": "rural_campus", "transport_links_score": 8, "local_transit_quality_score": 7,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 10,
            "sports_facilities_score": 10, "student_clubs_score": 9, "social_scene_intensity": 7,
            "health_mental_services_score": 9, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
        "sciences-po-paris": {
            "tuition_annual_eur": 14500, "total_annual_budget_eur": 26500, "local_cost_of_living_eur": 1200,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 8,
            "wanted_salary_start_eur": 44000, "graduate_employment_rate_pct": 91, "mandatory_internships_score": 9,
            "alumni_network_score": 9, "on_campus_recruiting_score": 9, "further_study_pathway_pct": 89,
            "teaching_style": "flipped_hybrid", "assessment_method": "continuous_projects", "instruction_language": "bilingual",
            "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 470,
            "double_degree_international": True, "international_student_ratio_pct": 49, "language_learning_support": True,
            "acceptance_rate_pct": 12, "typical_class_size": 25, "faculty_student_ratio_score": 8,
            "city_size_vibe": "major_metropolis", "transport_links_score": 10, "local_transit_quality_score": 10,
            "on_campus_housing_guaranteed": False, "library_study_24_7": True, "department_facilities_score": 8,
            "sports_facilities_score": 7, "student_clubs_score": 9, "social_scene_intensity": 9,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 8,
        },
        "universite-claude-bernard-lyon-1": {
            "tuition_annual_eur": 170, "total_annual_budget_eur": 9200, "local_cost_of_living_eur": 780,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 8,
            "wanted_salary_start_eur": 34000, "graduate_employment_rate_pct": 87, "mandatory_internships_score": 7,
            "alumni_network_score": 7, "on_campus_recruiting_score": 7, "further_study_pathway_pct": 84,
            "teaching_style": "theoretical_lecture", "assessment_method": "mixed", "instruction_language": "local_only",
            "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 190,
            "double_degree_international": True, "international_student_ratio_pct": 16, "language_learning_support": True,
            "acceptance_rate_pct": 48, "typical_class_size": 160, "faculty_student_ratio_score": 6,
            "city_size_vibe": "major_metropolis", "transport_links_score": 9, "local_transit_quality_score": 9,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 8,
            "sports_facilities_score": 9, "student_clubs_score": 8, "social_scene_intensity": 8,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 8,
        },
        "insa-lyon": {
            "tuition_annual_eur": 601, "total_annual_budget_eur": 9600, "local_cost_of_living_eur": 800,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 7,
            "wanted_salary_start_eur": 42000, "graduate_employment_rate_pct": 95, "mandatory_internships_score": 9,
            "alumni_network_score": 9, "on_campus_recruiting_score": 9, "entrepreneurship_support_score": 8,
            "further_study_pathway_pct": 65, "teaching_style": "hands_on_project", "assessment_method": "continuous_projects",
            "instruction_language": "bilingual", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 210,
            "double_degree_international": True, "international_student_ratio_pct": 22, "language_learning_support": True,
            "acceptance_rate_pct": 18, "typical_class_size": 32, "faculty_student_ratio_score": 8,
            "city_size_vibe": "major_metropolis", "transport_links_score": 9, "local_transit_quality_score": 9,
            "on_campus_housing_guaranteed": True, "library_study_24_7": False, "department_facilities_score": 9,
            "sports_facilities_score": 9, "student_clubs_score": 9, "social_scene_intensity": 8,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
        "eth-zurich": {
            "tuition_annual_eur": 1500, "total_annual_budget_eur": 24000, "local_cost_of_living_eur": 1900,
            "merit_scholarships_available": True, "alternance_available": False, "part_time_work_availability": 7,
            "wanted_salary_start_eur": 78000, "graduate_employment_rate_pct": 97, "mandatory_internships_score": 8,
            "alumni_network_score": 9, "on_campus_recruiting_score": 10, "entrepreneurship_support_score": 10,
            "further_study_pathway_pct": 88, "teaching_style": "theoretical_lecture", "assessment_method": "final_exams",
            "instruction_language": "bilingual", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 180,
            "double_degree_international": True, "international_student_ratio_pct": 41, "language_learning_support": True,
            "acceptance_rate_pct": 27, "typical_class_size": 120, "faculty_student_ratio_score": 8,
            "city_size_vibe": "major_metropolis", "transport_links_score": 10, "local_transit_quality_score": 10,
            "on_campus_housing_guaranteed": False, "library_study_24_7": True, "department_facilities_score": 10,
            "sports_facilities_score": 9, "student_clubs_score": 8, "social_scene_intensity": 7,
            "health_mental_services_score": 9, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
        "tu-munich": {
            "tuition_annual_eur": 300, "total_annual_budget_eur": 13500, "local_cost_of_living_eur": 1150,
            "merit_scholarships_available": True, "alternance_available": True, "part_time_work_availability": 9,
            "wanted_salary_start_eur": 55000, "graduate_employment_rate_pct": 95, "mandatory_internships_score": 9,
            "alumni_network_score": 9, "on_campus_recruiting_score": 9, "entrepreneurship_support_score": 9,
            "further_study_pathway_pct": 80, "teaching_style": "hands_on_project", "assessment_method": "mixed",
            "instruction_language": "english_taught", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 290,
            "double_degree_international": True, "international_student_ratio_pct": 39, "language_learning_support": True,
            "acceptance_rate_pct": 32, "typical_class_size": 140, "faculty_student_ratio_score": 7,
            "city_size_vibe": "major_metropolis", "transport_links_score": 10, "local_transit_quality_score": 9,
            "on_campus_housing_guaranteed": False, "library_study_24_7": True, "department_facilities_score": 9,
            "sports_facilities_score": 9, "student_clubs_score": 8, "social_scene_intensity": 8,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
        "tu-delft": {
            "tuition_annual_eur": 2530, "total_annual_budget_eur": 14500, "local_cost_of_living_eur": 1050,
            "merit_scholarships_available": True, "alternance_available": False, "part_time_work_availability": 7,
            "wanted_salary_start_eur": 48000, "graduate_employment_rate_pct": 94, "mandatory_internships_score": 8,
            "alumni_network_score": 8, "on_campus_recruiting_score": 9, "entrepreneurship_support_score": 9,
            "further_study_pathway_pct": 82, "teaching_style": "hands_on_project", "assessment_method": "continuous_projects",
            "instruction_language": "english_taught", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 230,
            "double_degree_international": True, "international_student_ratio_pct": 34, "language_learning_support": True,
            "acceptance_rate_pct": 38, "typical_class_size": 45, "faculty_student_ratio_score": 8,
            "city_size_vibe": "mid_student_town", "transport_links_score": 9, "local_transit_quality_score": 9,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 10,
            "sports_facilities_score": 9, "student_clubs_score": 9, "social_scene_intensity": 8,
            "health_mental_services_score": 8, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
        "ku-leuven": {
            "tuition_annual_eur": 1116, "total_annual_budget_eur": 11500, "local_cost_of_living_eur": 880,
            "merit_scholarships_available": True, "alternance_available": False, "part_time_work_availability": 8,
            "wanted_salary_start_eur": 42000, "graduate_employment_rate_pct": 92, "mandatory_internships_score": 7,
            "alumni_network_score": 8, "on_campus_recruiting_score": 8, "entrepreneurship_support_score": 8,
            "further_study_pathway_pct": 84, "teaching_style": "theoretical_lecture", "assessment_method": "final_exams",
            "instruction_language": "english_taught", "undergrad_research_opportunities": True, "erasmus_bilateral_partners_count": 400,
            "double_degree_international": True, "international_student_ratio_pct": 23, "language_learning_support": True,
            "acceptance_rate_pct": 45, "typical_class_size": 110, "faculty_student_ratio_score": 7,
            "city_size_vibe": "mid_student_town", "transport_links_score": 9, "local_transit_quality_score": 9,
            "on_campus_housing_guaranteed": True, "library_study_24_7": True, "department_facilities_score": 9,
            "sports_facilities_score": 9, "student_clubs_score": 9, "social_scene_intensity": 8,
            "health_mental_services_score": 9, "disability_neurodiversity_support": True, "student_satisfaction_score": 9,
        },
    }
    uni_ids = {
        r["slug"]: int(r["id"])
        for r in conn.execute("SELECT id, slug FROM universities").fetchall()
    }
    rows: list[tuple[Any, ...]] = []
    for slug, prof in demo_profiles.items():
        uid = uni_ids.get(slug)
        if uid:
            rows.extend(_build_demo_criteria_rows(uid, prof, defs))
    if rows:
        conn.executemany(
            """
            INSERT OR IGNORE INTO university_criteria_values
                (university_id, criterion_id, num_value, bool_value, text_value)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )


def _build_demo_criteria_rows(
    uid: int,
    prof: dict[str, Any],
    defs: dict[str, tuple[int, str]],
) -> list[tuple[Any, ...]]:
    is_metro = prof.get("city_size_vibe") == "major_metropolis"
    merged = {
        "emergency_hardship_funds": True,
        "curriculum_elective_flexibility": 8,
        "interdisciplinary_flexibility": True,
        "mandatory_study_abroad": False,
        "flexible_attendance_recorded": True,
        "entry_requirement_type": "grades_only",
        "safety_walkability_score": 8 if is_metro else 9,
        "off_campus_rental_ease": 4 if is_metro else 7,
        "catered_meal_plan_available": True,
        "housing_proximity_minutes": 25 if is_metro else 12,
        "essentials_proximity_score": 9 if is_metro else 8,
        "campus_layout_type": "city_center_scattered" if is_metro else "self_contained_green",
        "campus_it_wifi_score": 9,
        "industry_alignment_type": "research_academic",
        **prof,
    }
    rows: list[tuple[Any, ...]] = []
    for code, val in merged.items():
        meta = defs.get(code)
        if not meta:
            continue
        cid, vtype = meta
        rows.append((
            uid,
            cid,
            float(val) if vtype == "numeric" else None,
            int(bool(val)) if vtype == "boolean" else None,
            str(val) if vtype in ("enum", "text") else None,
        ))
    return rows


