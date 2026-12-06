from db_init import (
    DB_PATH,
    get_connection,
    init_db,
    upsert_dispositif,
    upsert_etablissement,
    upsert_pays,
)

DATE_MAJ = "2026-12-05"
_NAT_AID = "Aides Nationales / Gouvernementales"
_TYPE_MERIT = "Bourse au mérite"
_TYPE_SOCIAL = "Bourse sur critères sociaux"
_TYPE_MOBILITY = "Mobilité"
_TYPE_WAIVER = "Exonération de frais"
_LEVEL_INST = "Établissement"
_LEVEL_EURO = "Européen"
_COUNTRY_NL = "Pays-Bas"
_COUNTRY_SE = "Suède"


def seed_lot1() -> None:
    init_db()
    with get_connection() as conn:
        # ------------------------------------------------------------------
        # 1. PAYS (Lot 1 : France, Allemagne, Pays-Bas, Suède, Suisse)
        # ------------------------------------------------------------------
        pays_ids = {
            "France": upsert_pays(conn, "France", True, 1100),
            "Allemagne": upsert_pays(conn, "Allemagne", True, 992),
            _COUNTRY_NL: upsert_pays(conn, _COUNTRY_NL, True, 1100),
            _COUNTRY_SE: upsert_pays(conn, _COUNTRY_SE, True, 1000),
            "Suisse": upsert_pays(conn, "Suisse", False, 2000),
        }

        # ------------------------------------------------------------------
        # 2. ÉTABLISSEMENTS (dont 1 entrée générique nationale par pays)
        # ------------------------------------------------------------------
        etab_specs = [
            # France
            ("France", _NAT_AID, "Public", None, "https://www.campusfrance.org"),
            ("France", "Sorbonne Université", "Public", 255.0, "https://www.sorbonne-universite.fr"),
            ("France", "Université Paris-Saclay", "Public", 255.0, "https://www.universite-paris-saclay.fr"),
            ("France", "École Polytechnique (IP Paris)", "Public", None, "https://www.polytechnique.edu"),
            ("France", "INSA Lyon", "Public", 630.0, "https://www.insa-lyon.fr"),
            # Allemagne
            ("Allemagne", _NAT_AID, "Public", 0.0, "https://www.daad.de"),
            ("Allemagne", "Technical University of Munich (TUM)", "Public", 0.0, "https://www.tum.de"),
            ("Allemagne", "RWTH Aachen University", "Public", 0.0, "https://www.rwth-aachen.de"),
            ("Allemagne", "Karlsruhe Institute of Technology (KIT)", "Public", 0.0, "https://www.kit.edu"),
            ("Allemagne", "Technical University of Berlin (TU Berlin)", "Public", 0.0, "https://www.tu.berlin"),
            # Pays-Bas
            (_COUNTRY_NL, _NAT_AID, "Public", 2530.0, "https://www.studyinnl.org"),
            (_COUNTRY_NL, "Delft University of Technology (TU Delft)", "Public", 2530.0, "https://www.tudelft.nl"),
            (_COUNTRY_NL, "Eindhoven University of Technology (TU/e)", "Public", 2530.0, "https://www.tue.nl"),
            (_COUNTRY_NL, "University of Amsterdam (UvA)", "Public", 2530.0, "https://www.uva.nl"),
            # Suède
            (_COUNTRY_SE, _NAT_AID, "Public", 0.0, "https://studyinsweden.se"),
            (_COUNTRY_SE, "KTH Royal Institute of Technology", "Public", 0.0, "https://www.kth.se"),
            (_COUNTRY_SE, "Chalmers University of Technology", "Public", 0.0, "https://www.chalmers.se"),
            (_COUNTRY_SE, "Lund University", "Public", 0.0, "https://www.lunduniversity.lu.se"),
            # Suisse
            ("Suisse", _NAT_AID, "Public", None, "https://www.sbfi.admin.ch"),
            ("Suisse", "ETH Zürich", "Public", 1500.0, "https://ethz.ch"),
            ("Suisse", "EPFL (École Polytechnique Fédérale de Lausanne)", "Public", 1500.0, "https://www.epfl.ch"),
            ("Suisse", "University of Zurich (UZH)", "Public", 1500.0, "https://www.uzh.ch"),
        ]

        etab_ids = {}
        for pays_nom, nom, typ, frais, url in etab_specs:
            etab_ids[nom] = upsert_etablissement(
                conn, pays_ids[pays_nom], nom, typ, frais, url
            )

        # ------------------------------------------------------------------
        # 3. DISPOSITIFS DE FINANCEMENT (Européen / National / Établissement)
        # ------------------------------------------------------------------
        dispositifs = [
            # --- FRANCE ---
            (_NAT_AID, "National", "Bourse sur critères sociaux (CROUS)", _TYPE_SOCIAL, "1 454 € à 6 335 € / an (échelons 0bis à 7)", "Ressources du foyer fiscal, âge < 28 ans, assiduité ; ouvert aux citoyens UE sous conditions de résidence/emploi", "Oui", "https://www.etudiant.gouv.fr", DATE_MAJ),
            (_NAT_AID, "National", "Aide à la Mobilité Internationale (AMI)", _TYPE_MOBILITY, "400 € / mois (2 à 9 mois)", "Boursier CROUS en mobilité d'études ou de stage à l'étranger", "Oui", "https://www.etudiant.gouv.fr", DATE_MAJ),
            (_NAT_AID, "National", "Bourse France Excellence Eiffel", _TYPE_MERIT, "1 181 € / mois (Master) ou 1 800 € / mois (Doctorat)", "Étudiants étrangers d'excellence (Master <= 27 ans, Doctorat <= 32 ans), candidature portée par l'établissement", "Non", "https://www.campusfrance.org/fr/le-programme-de-bourses-france-excellence-eiffel", DATE_MAJ),
            ("Sorbonne Université", _LEVEL_EURO, "Erasmus+ Mobilité Études & Stages", _TYPE_MOBILITY, "250 € à 600 € / mois selon pays d'accueil", "Inscription en cursus diplômant à Sorbonne Université, mobilité 2 à 12 mois en Europe", "Oui", "https://www.sorbonne-universite.fr", DATE_MAJ),
            ("Université Paris-Saclay", _LEVEL_INST, "Bourse Internationale de Master Paris-Saclay (IDEX)", _TYPE_MERIT, "10 000 € / an (+ jusqu'à 1 000 € frais de voyage)", "Étudiants internationaux admis en Master à Paris-Saclay sur critères d'excellence académique", "Non", "https://www.universite-paris-saclay.fr", DATE_MAJ),
            ("École Polytechnique (IP Paris)", _LEVEL_INST, "Bourses d'excellence & exonération de frais IP Paris", _TYPE_WAIVER, None, "Attribution sur critères sociaux et/ou d'excellence académique pour les cycles Ingénieur, Bachelor et Master", "Partiel", "https://www.polytechnique.edu", DATE_MAJ),
            ("INSA Lyon", _LEVEL_INST, "Formation d'ingénieur par apprentissage (Alternance)", "Alternance", "Exonération des frais de scolarité + salaire (% du SMIC)", "Contrat d'apprentissage avec une entreprise partenaire en France", "Partiel", "https://www.insa-lyon.fr", DATE_MAJ),

            # --- ALLEMAGNE ---
            (_NAT_AID, "National", "DAAD Study Scholarships (STEM / Master)", _TYPE_MERIT, "992 € / mois + assurance maladie + indemnité voyage", "Diplômés internationaux avec excellent dossier académique pour un Master en Allemagne", "Non", "https://www.daad.de/en/", DATE_MAJ),
            (_NAT_AID, "National", "BAföG (Aide fédérale à la formation)", _TYPE_SOCIAL, "Jusqu'à 992 € / mois (50% bourse, 50% prêt sans intérêt)", "Citoyens allemands ou citoyens UE résidant durablement en Allemagne, selon revenus", "Partiel", "https://www.bafög.de", DATE_MAJ),
            (_NAT_AID, "National", "Deutschlandstipendium", _TYPE_MERIT, "300 € / mois (3 600 € / an)", "Excellence académique et engagement sociétal, toutes nationalités", "Oui", "https://www.deutschlandstipendium.de", DATE_MAJ),
            ("Technical University of Munich (TUM)", _LEVEL_INST, "TUM Tuition Fee Waivers & Scholarships (Non-EU)", _TYPE_WAIVER, "Exonération partielle ou totale des frais hors-UE", "Étudiants hors-UE soumis aux frais de scolarité TUM, sur critères de mérite ou sociaux", "Partiel", "https://www.tum.de/en/studies/fees", DATE_MAJ),
            ("RWTH Aachen University", _LEVEL_EURO, "Erasmus+ Mobilité Études & Stages (RWTH)", _TYPE_MOBILITY, "300 € à 600 € / mois", "Étudiants inscrits à RWTH Aachen effectuant une mobilité en Europe", "Oui", "https://www.rwth-aachen.de", DATE_MAJ),
            ("Karlsruhe Institute of Technology (KIT)", _LEVEL_INST, "Statut HiWi (Studentische Hilfskraft / Assistant)", "Alternance", None, "Étudiants inscrits au KIT recrutés comme assistants de recherche ou d'enseignement", "Oui", "https://www.kit.edu", DATE_MAJ),
            ("Technical University of Berlin (TU Berlin)", _LEVEL_EURO, "Erasmus Mundus Joint Masters (EMJM) éligibilité", _TYPE_MOBILITY, "1 400 € / mois (bourse EMJM complète)", "Candidature directe aux masters conjoints Erasmus Mundus hébergés ou partenaires", "Non", "https://www.tu.berlin", DATE_MAJ),

            # --- PAYS-BAS ---
            (_NAT_AID, "National", "NL Scholarship (ex-Holland Scholarship)", _TYPE_MERIT, "5 000 € (versés la première année)", "Étudiants hors-EEE admis en Bachelor ou Master aux Pays-Bas", "Partiel", "https://www.studyinnl.org/finances/nl-scholarship", DATE_MAJ),
            (_NAT_AID, "National", "DUO Student Finance (Prêt & bourse UE/EEE)", "Prêt garanti", None, "Étudiants UE/EEE travaillant aux Pays-Bas (>= 32h/mois) ou résidant depuis >= 5 ans", "Partiel", "https://duo.nl/particulier/student-finance/", DATE_MAJ),
            ("Delft University of Technology (TU Delft)", _LEVEL_INST, "Justus & Louise van Effen Excellence Scholarship", _TYPE_MERIT, "Exonération complète des frais + allocation de vie", "Étudiants internationaux d'excellence admis en MSc à TU Delft", "Non", "https://www.tudelft.nl/en/education/practical-matters/scholarships", DATE_MAJ),
            ("Eindhoven University of Technology (TU/e)", _LEVEL_INST, "Amandus H. Lundqvist Scholarship Program (ALSP)", _TYPE_MERIT, "Exonération frais de scolarité + 5 000 € / an", "Étudiants internationaux top 5% admis en Master à TU/e", "Non", "https://www.tue.nl", DATE_MAJ),
            ("University of Amsterdam (UvA)", _LEVEL_EURO, "Erasmus+ Mobilité (UvA)", _TYPE_MOBILITY, "250 € à 600 € / mois", "Étudiants inscrits à l'UvA en mobilité d'études ou de stage en Europe", "Oui", "https://www.uva.nl", DATE_MAJ),

            # --- SUÈDE ---
            (_NAT_AID, "National", "CSN Student Aid (Bourse + Prêt d'État)", "Prêt garanti", None, "Citoyens suédois ou UE/EEE ayant un droit de séjour permanent ou un emploi en Suède", "Partiel", "https://www.csn.se", DATE_MAJ),
            (_NAT_AID, "National", "Exonération totale des frais de scolarité (UE/EEE/Suisse)", _TYPE_WAIVER, "0 € de frais de scolarité", "Citoyens de l'UE, de l'EEE ou de la Suisse inscrits dans une université publique suédoise", "Oui", "https://studyinsweden.se", DATE_MAJ),
            ("KTH Royal Institute of Technology", _LEVEL_INST, "KTH Scholarship (Hors-UE)", _TYPE_WAIVER, "Exonération des frais de scolarité Master", "Étudiants hors-UE/EEE admis en programme Master à KTH sur critères d'excellence", "Non", "https://www.kth.se/en/studies/master/scholarships", DATE_MAJ),
            ("Chalmers University of Technology", _LEVEL_INST, "IPOET Scholarships (Chalmers)", _TYPE_WAIVER, "Réduction de 75% des frais de scolarité", "Étudiants hors-UE/EEE admis en Master à Chalmers", "Non", "https://www.chalmers.se", DATE_MAJ),
            ("Lund University", _LEVEL_INST, "Lund University Global Scholarship", _TYPE_WAIVER, "Exonération de 25% à 100% des frais de scolarité", "Étudiants hors-UE/EEE à haut potentiel académique admis à Lund", "Non", "https://www.lunduniversity.lu.se", DATE_MAJ),

            # --- SUISSE ---
            (_NAT_AID, "National", "Bourses d'excellence de la Confédération suisse (CFBE)", _TYPE_MERIT, "1 920 CHF / mois (Doctorat / Postdoc)", "Chercheurs et doctorants étrangers titulaires d'un Master, sélection sur dossier", "Non", "https://www.sbfi.admin.ch", DATE_MAJ),
            (_NAT_AID, "National", "Swiss-European Mobility Programme (SEMP)", _TYPE_MOBILITY, "380 à 440 CHF / mois selon pays", "Alternative suisse à Erasmus+ pour les échanges entre universités suisses et européennes", "Oui", "https://movetia.ch", DATE_MAJ),
            ("ETH Zürich", _LEVEL_INST, "Excellence Scholarship & Opportunity Programme (ESOP)", _TYPE_MERIT, "12 000 CHF / semestre + exonération des frais de scolarité", "Top 10% des candidats admis en Master à l'ETH Zürich", "Non", "https://ethz.ch/students/en/studies/financial/scholarships/excellencescholarship.html", DATE_MAJ),
            ("EPFL (École Polytechnique Fédérale de Lausanne)", _LEVEL_INST, "Bourses d'excellence Master EPFL", _TYPE_MERIT, "10 000 CHF / semestre + réservation logement", "Candidats externes et internes d'excellence admis en Master à l'EPFL", "Non", "https://www.epfl.ch/education/studies/en/financing-study/grants/excellence-fellowships/", DATE_MAJ),
            ("University of Zurich (UZH)", _LEVEL_INST, "UZH Student Grants (Aides sociales internes)", _TYPE_SOCIAL, None, "Étudiants inscrits à l'UZH en situation financière difficile après la 1re année", "Partiel", "https://www.uzh.ch", DATE_MAJ),
        ]

        # Note: pour éviter toute collision de nom entre _NAT_AID
        # de pays différents, on résout l'id via pays + nom d'établissement.
        pays_by_etab_url = {}
        for pays_nom, nom, typ, frais, url in etab_specs:
            etab_id = etab_ids[nom]
            if nom == _NAT_AID:
                pays_by_etab_url[(pays_nom, nom)] = etab_id
            else:
                pays_by_etab_url[nom] = etab_id

        # Mapping explicite pour les aides nationales par pays
        national_map = {
            "Bourse sur critères sociaux (CROUS)": "France",
            "Aide à la Mobilité Internationale (AMI)": "France",
            "Bourse France Excellence Eiffel": "France",
            "DAAD Study Scholarships (STEM / Master)": "Allemagne",
            "BAföG (Aide fédérale à la formation)": "Allemagne",
            "Deutschlandstipendium": "Allemagne",
            "NL Scholarship (ex-Holland Scholarship)": _COUNTRY_NL,
            "DUO Student Finance (Prêt & bourse UE/EEE)": _COUNTRY_NL,
            "CSN Student Aid (Bourse + Prêt d'État)": _COUNTRY_SE,
            "Exonération totale des frais de scolarité (UE/EEE/Suisse)": _COUNTRY_SE,
            "Bourses d'excellence de la Confédération suisse (CFBE)": "Suisse",
            "Swiss-European Mobility Programme (SEMP)": "Suisse",
        }

        for etab_nom, niveau, nom_disp, cat, montant, criteres, cumul, url, dmaj in dispositifs:
            if etab_nom == _NAT_AID:
                target_id = pays_by_etab_url[(national_map[nom_disp], etab_nom)]
            else:
                target_id = pays_by_etab_url[etab_nom]
            upsert_dispositif(
                conn,
                target_id,
                niveau,
                nom_disp,
                cat,
                montant,
                criteres,
                cumul,
                url,
                dmaj,
            )

        conn.commit()

        # Résumé SQL
        for table in ("pays", "etablissements", "dispositifs_financement"):
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"SELECT COUNT(*) FROM {table} -> {count}")


if __name__ == "__main__":
    seed_lot1()
    print(f"Base mise à jour : {DB_PATH}")
