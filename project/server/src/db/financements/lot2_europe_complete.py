from db_init import (
    DB_PATH,
    get_connection,
    init_db,
    upsert_dispositif,
    upsert_etablissement,
    upsert_pays,
)

DATE_MAJ = "2026-12-05"


def seed_lot2() -> None:
    init_db()
    with get_connection() as conn:
        # ------------------------------------------------------------------
        # 1. PAYS (Lot 2 : reste de l'Espace Européen de l'Enseignement Supérieur)
        # ------------------------------------------------------------------
        pays_specs = [
            ("Royaume-Uni", False, 1400),
            ("Irlande", True, 1300),
            ("Belgique", True, 1000),
            ("Danemark", True, 1150),
            ("Autriche", True, 1050),
            ("Finlande", True, 950),
            ("Norvège", True, 1250),
            ("Espagne", True, 900),
            ("Italie", True, 950),
            ("Portugal", True, 800),
            ("Pologne", True, 650),
            ("République tchèque", True, 700),
            ("Hongrie", True, 650),
            ("Grèce", True, 700),
            ("Roumanie", True, 600),
            ("Estonie", True, 750),
            ("Lituanie", True, 650),
            ("Lettonie", True, 650),
            ("Slovénie", True, 700),
            ("Slovaquie", True, 650),
            ("Croatie", True, 650),
            ("Bulgarie", True, 550),
            ("Luxembourg", True, 1400),
            ("Islande", True, 1350),
            ("Malte", True, 900),
            ("Chypre", True, 850),
        ]

        pays_ids = {}
        for nom, ue_eee, cout_vie in pays_specs:
            pays_ids[nom] = upsert_pays(conn, nom, ue_eee, cout_vie)

        # ------------------------------------------------------------------
        # 2. ÉTABLISSEMENTS (entrée nationale + universités phares par pays)
        # ------------------------------------------------------------------
        etab_specs = [
            # Royaume-Uni
            ("Royaume-Uni", "Aides Nationales / Gouvernementales", "Public", None, "https://study-uk.britishcouncil.org"),
            ("Royaume-Uni", "University of Oxford", "Public", None, "https://www.ox.ac.uk"),
            ("Royaume-Uni", "Imperial College London", "Public", None, "https://www.imperial.ac.uk"),
            # Irlande
            ("Irlande", "Aides Nationales / Gouvernementales", "Public", 3000.0, "https://www.educationinireland.com"),
            ("Irlande", "Trinity College Dublin", "Public", None, "https://www.tcd.ie"),
            # Belgique
            ("Belgique", "Aides Nationales / Gouvernementales", "Public", 835.0, "https://www.studyinbelgium.be"),
            ("Belgique", "KU Leuven", "Public", 1116.0, "https://www.kuleuven.be"),
            ("Belgique", "Université catholique de Louvain (UCLouvain)", "Public", 835.0, "https://uclouvain.be"),
            # Danemark
            ("Danemark", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyindenmark.dk"),
            ("Danemark", "Technical University of Denmark (DTU)", "Public", 0.0, "https://www.dtu.dk"),
            # Autriche
            ("Autriche", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyinaustria.at"),
            ("Autriche", "TU Wien (Vienna University of Technology)", "Public", 0.0, "https://www.tuwien.at"),
            # Finlande
            ("Finlande", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.studyinfinland.fi"),
            ("Finlande", "Aalto University", "Public", 0.0, "https://www.aalto.fi"),
            # Norvège
            ("Norvège", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyinnorway.no"),
            ("Norvège", "NTNU (Norwegian University of Science and Technology)", "Public", 0.0, "https://www.ntnu.edu"),
            # Espagne
            ("Espagne", "Aides Nationales / Gouvernementales", "Public", None, "https://www.universidades.gob.es"),
            ("Espagne", "Universitat Politècnica de Catalunya (UPC)", "Public", None, "https://www.upc.edu"),
            ("Espagne", "Universidad Politécnica de Madrid (UPM)", "Public", None, "https://www.upm.es"),
            # Italie
            ("Italie", "Aides Nationales / Gouvernementales", "Public", None, "https://studyinitaly.esteri.it"),
            ("Italie", "Politecnico di Milano", "Public", None, "https://www.polimi.it"),
            ("Italie", "Politecnico di Torino", "Public", None, "https://www.polito.it"),
            # Portugal
            ("Portugal", "Aides Nationales / Gouvernementales", "Public", 697.0, "https://www.study-research.pt"),
            ("Portugal", "Universidade de Lisboa (Técnico Lisboa)", "Public", 697.0, "https://tecnico.ulisboa.pt"),
            # Pologne
            ("Pologne", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://study.gov.pl"),
            ("Pologne", "Warsaw University of Technology", "Public", 0.0, "https://www.pw.edu.pl"),
            # République tchèque
            ("République tchèque", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.studyin.cz"),
            ("République tchèque", "Czech Technical University in Prague (CTU)", "Public", 0.0, "https://www.cvut.cz"),
            # Hongrie
            ("Hongrie", "Aides Nationales / Gouvernementales", "Public", None, "https://studyinhungary.hu"),
            ("Hongrie", "Budapest University of Technology and Economics (BME)", "Public", None, "https://www.bme.hu"),
            # Grèce
            ("Grèce", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyingreece.edu.gr"),
            ("Grèce", "National Technical University of Athens (NTUA)", "Public", 0.0, "https://www.ntua.gr"),
            # Roumanie
            ("Roumanie", "Aides Nationales / Gouvernementales", "Public", None, "https://studyinromania.gov.ro"),
            ("Roumanie", "University Politehnica of Bucharest", "Public", None, "https://upb.ro"),
            # Estonie
            ("Estonie", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.studyinestonia.ee"),
            ("Estonie", "Tallinn University of Technology (TalTech)", "Public", 0.0, "https://taltech.ee"),
            # Lituanie
            ("Lituanie", "Aides Nationales / Gouvernementales", "Public", None, "https://studyin.lt"),
            ("Lituanie", "Vilnius Gediminas Technical University (VILNIUS TECH)", "Public", None, "https://vilniustech.lt"),
            # Lettonie
            ("Lettonie", "Aides Nationales / Gouvernementales", "Public", None, "https://www.studyinlatvia.lv"),
            ("Lettonie", "Riga Technical University (RTU)", "Public", None, "https://www.rtu.lv"),
            # Slovénie
            ("Slovénie", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyinslovenia.si"),
            ("Slovénie", "University of Ljubljana", "Public", 0.0, "https://www.uni-lj.si"),
            # Slovaquie
            ("Slovaquie", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.studyinslovakia.saia.sk"),
            ("Slovaquie", "Slovak University of Technology in Bratislava (STU)", "Public", 0.0, "https://www.stuba.sk"),
            # Croatie
            ("Croatie", "Aides Nationales / Gouvernementales", "Public", None, "https://www.studyincroatia.hr"),
            ("Croatie", "University of Zagreb", "Public", None, "https://www.unizg.hr"),
            # Bulgarie
            ("Bulgarie", "Aides Nationales / Gouvernementales", "Public", None, "https://www.mon.bg"),
            ("Bulgarie", "Technical University of Sofia", "Public", None, "https://tu-sofia.bg"),
            # Luxembourg
            ("Luxembourg", "Aides Nationales / Gouvernementales", "Public", 400.0, "https://mengstudien.public.lu"),
            ("Luxembourg", "University of Luxembourg", "Public", 400.0, "https://www.uni.lu"),
            # Islande
            ("Islande", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://studyiniceland.is"),
            ("Islande", "University of Iceland", "Public", 0.0, "https://english.hi.is"),
            # Malte
            ("Malte", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.um.edu.mt"),
            # Chypre
            ("Chypre", "Aides Nationales / Gouvernementales", "Public", 0.0, "https://www.ucy.ac.cy"),
        ]

        national_ids = {}
        etab_ids = {}
        for pays_nom, nom, typ, frais, url in etab_specs:
            eid = upsert_etablissement(conn, pays_ids[pays_nom], nom, typ, frais, url)
            if nom == "Aides Nationales / Gouvernementales":
                national_ids[pays_nom] = eid
            else:
                etab_ids[nom] = eid

        # ------------------------------------------------------------------
        # 3. DISPOSITIFS DE FINANCEMENT (Européen / National / Établissement)
        # ------------------------------------------------------------------
        # Aides nationales spécifiques
        national_dispositifs = [
            ("Royaume-Uni", "National", "Chevening Scholarships", "Bourse au mérite", "Frais de scolarité + allocation mensuelle + voyage", "Diplômés internationaux (Master 1 an) avec potentiel de leadership", "Non", "https://www.chevening.org", DATE_MAJ),
            ("Royaume-Uni", "National", "Turing Scheme", "Mobilité", None, "Étudiants inscrits au Royaume-Uni en mobilité internationale", "Oui", "https://www.turing-scheme.org.uk", DATE_MAJ),
            ("Irlande", "National", "SUSI Student Grant", "Bourse sur critères sociaux", None, "Résidents UE/EEE en Irlande selon revenus du foyer", "Partiel", "https://www.susi.ie", DATE_MAJ),
            ("Irlande", "National", "Government of Ireland International Education Scholarships", "Bourse au mérite", "10 000 € / an + exonération des frais", "Étudiants hors-UE/EEE admis en Master ou Doctorat en Irlande", "Non", "https://hea.ie", DATE_MAJ),
            ("Belgique", "National", "Bourses d'études Fédération Wallonie-Bruxelles / Vlaamse Overheid", "Bourse sur critères sociaux", None, "Étudiants UE répondant aux critères de résidence et de revenus", "Oui", "https://www.studyinbelgium.be", DATE_MAJ),
            ("Danemark", "National", "SU (Statens Uddannelsesstøtte)", "Bourse sur critères sociaux", None, "Citoyens danois ou citoyens UE/EEE travaillant >= 10-12h/semaine au Danemark", "Partiel", "https://www.su.dk", DATE_MAJ),
            ("Danemark", "National", "Exonération des frais de scolarité (UE/EEE/Suisse)", "Exonération de frais", "0 € de frais de scolarité", "Citoyens UE/EEE/Suisse dans les universités publiques danoises", "Oui", "https://studyindenmark.dk", DATE_MAJ),
            ("Autriche", "National", "OeAD Scholarships (Ernst Mach / Franz Werfel)", "Bourse au mérite", None, "Étudiants et chercheurs internationaux en Autriche", "Non", "https://oead.at", DATE_MAJ),
            ("Finlande", "National", "Exonération des frais de scolarité (UE/EEE/Suisse)", "Exonération de frais", "0 € de frais de scolarité", "Citoyens UE/EEE/Suisse dans les universités publiques finlandaises", "Oui", "https://www.studyinfinland.fi", DATE_MAJ),
            ("Norvège", "National", "Lånekassen (Bourse & Prêt d'État)", "Prêt garanti", None, "Citoyens norvégiens ou UE/EEE sous conditions de résidence/travail", "Partiel", "https://lanekassen.no", DATE_MAJ),
            ("Norvège", "National", "Exonération des frais de scolarité (UE/EEE/Suisse)", "Exonération de frais", "0 € de frais de scolarité", "Citoyens UE/EEE/Suisse dans les universités publiques norvégiennes", "Oui", "https://studyinnorway.no", DATE_MAJ),
            ("Espagne", "National", "Becas del Ministerio de Educación (MEFP)", "Bourse sur critères sociaux", None, "Résidents UE en Espagne selon critères académiques et de revenus", "Partiel", "https://www.becaseducacion.gob.es", DATE_MAJ),
            ("Italie", "National", "Bourses régionales DSU (Diritto allo Studio Universitario)", "Bourse sur critères sociaux", "Exonération frais + logement/repas + bourse selon ISEE", "Étudiants de toutes nationalités selon revenu familial (ISEE)", "Non", "https://studyinitaly.esteri.it", DATE_MAJ),
            ("Portugal", "National", "Bolsas de Estudo DGES", "Bourse sur critères sociaux", None, "Étudiants inscrits au Portugal répondant aux critères sociaux DGES", "Oui", "https://www.dges.gov.pt", DATE_MAJ),
            ("Pologne", "National", "NAWA Scholarships (Banach / Anders)", "Bourse au mérite", None, "Étudiants internationaux admis en Pologne selon programme NAWA", "Non", "https://nawa.gov.pl", DATE_MAJ),
            ("République tchèque", "National", "Exonération des frais (programmes en langue tchèque)", "Exonération de frais", "0 € de frais de scolarité", "Toutes nationalités pour les cursus enseignés en tchèque dans le public", "Oui", "https://www.studyin.cz", DATE_MAJ),
            ("Hongrie", "National", "Stipendium Hungaricum", "Bourse au mérite", "Exonération frais + allocation mensuelle + logement", "Étudiants internationaux issus des pays partenaires", "Non", "https://stipendiumhungaricum.hu", DATE_MAJ),
            ("Grèce", "National", "IKY State Scholarships", "Bourse au mérite", None, "Étudiants grecs et internationaux selon appels à candidatures IKY", "Non", "https://www.iky.gr", DATE_MAJ),
            ("Roumanie", "National", "Bourses du Ministère des Affaires Étrangères (MAE)", "Bourse au mérite", "Exonération frais + allocation mensuelle", "Étudiants hors-UE admis en Roumanie", "Non", "https://scholarships.studyinromania.gov.ro", DATE_MAJ),
            ("Estonie", "National", "Dora Plus / Education and Youth Board Scholarships", "Bourse au mérite", None, "Étudiants internationaux en Master ou Doctorat en Estonie", "Partiel", "https://www.studyinestonia.ee", DATE_MAJ),
            ("Lituanie", "National", "Lithuanian State Scholarships", "Bourse au mérite", None, "Étudiants internationaux pour Master ou séjours de recherche", "Non", "https://studyin.lt", DATE_MAJ),
            ("Lettonie", "National", "Latvian State Scholarships", "Bourse au mérite", None, "Étudiants et chercheurs de pays partenaires", "Non", "https://www.viaa.gov.lv", DATE_MAJ),
            ("Slovénie", "National", "Exonération des frais de scolarité (UE/EEE)", "Exonération de frais", "0 € de frais de scolarité (Licence/Master temps plein)", "Citoyens UE/EEE dans les universités publiques slovènes", "Oui", "https://studyinslovenia.si", DATE_MAJ),
            ("Slovaquie", "National", "National Scholarship Programme (NSP)", "Mobilité", None, "Étudiants et doctorants internationaux en mobilité en Slovaquie", "Partiel", "https://www.scholarships.sk", DATE_MAJ),
            ("Croatie", "National", "Bourses d'État croates (MZO)", "Bourse sur critères sociaux", None, "Étudiants inscrits en Croatie selon critères socio-économiques", "Partiel", "https://mzo.gov.hr", DATE_MAJ),
            ("Bulgarie", "National", "Bourses gouvernementales bulgares", "Bourse sur critères sociaux", None, "Étudiants inscrits dans les universités publiques bulgares", "Partiel", "https://www.mon.bg", DATE_MAJ),
            ("Luxembourg", "National", "AideFi (Aide financière de l'État pour études supérieures)", "Bourse sur critères sociaux", None, "Résidents luxembourgeois ou enfants de travailleurs frontaliers", "Partiel", "https://mengstudien.public.lu", DATE_MAJ),
            ("Islande", "National", "Menntasjóður námsmanna (Prêt étudiant d'État)", "Prêt garanti", None, "Citoyens islandais et résidents UE/EEE éligibles", "Partiel", "https://www.menntasjodur.is", DATE_MAJ),
            ("Malte", "National", "Stipends & Maintenance Grants (Malta)", "Bourse sur critères sociaux", None, "Citoyens maltais et résidents UE éligibles", "Oui", "https://education.gov.mt", DATE_MAJ),
            ("Chypre", "National", "Cyprus State Scholarship Foundation (IKYK)", "Bourse au mérite", None, "Citoyens chypriotes et UE selon critères académiques et sociaux", "Partiel", "https://www.ikyk.org.cy", DATE_MAJ),
        ]

        for pays_nom, niveau, nom_disp, cat, montant, criteres, cumul, url, dmaj in national_dispositifs:
            upsert_dispositif(
                conn,
                national_ids[pays_nom],
                niveau,
                nom_disp,
                cat,
                montant,
                criteres,
                cumul,
                url,
                dmaj,
            )

        # Aides Européennes (Erasmus+ pour les pays membres/associés) & Établissement
        for pays_nom, ue_eee, _ in pays_specs:
            if ue_eee:
                upsert_dispositif(
                    conn,
                    national_ids[pays_nom],
                    "Européen",
                    f"Erasmus+ Mobilité Études & Stages ({pays_nom})",
                    "Mobilité",
                    "250 € à 600 € / mois selon destination",
                    "Étudiants inscrits dans un établissement titulaire de la charte ECHE",
                    "Oui",
                    "https://erasmus-plus.ec.europa.eu",
                    DATE_MAJ,
                )

        etab_dispositifs = [
            ("University of Oxford", "Établissement", "Clarendon Fund Scholarships", "Bourse au mérite", "Frais de scolarité complets + allocation de vie", "Excellence académique pour les candidats Graduate (Master/DPhil)", "Non", "https://www.ox.ac.uk/clarendon", DATE_MAJ),
            ("Imperial College London", "Établissement", "Imperial President's PhD Scholarships", "Bourse au mérite", "Frais de scolarité complets + allocation annuelle", "Candidats doctorants d'excellence à Imperial College London", "Non", "https://www.imperial.ac.uk", DATE_MAJ),
            ("KU Leuven", "Établissement", "Science@Leuven Scholarship", "Bourse au mérite", "Jusqu'à 12 000 € / an", "Étudiants internationaux d'excellence admis en Master à la Faculté des Sciences", "Non", "https://wet.kuleuven.be/english/scienceatleuvenscholarship", DATE_MAJ),
            ("Aalto University", "Établissement", "Aalto University Scholarship Programme (Hors-UE)", "Exonération de frais", "Exonération de 50% ou 100% des frais de scolarité", "Étudiants hors-UE/EEE soumis aux frais de scolarité à Aalto", "Non", "https://www.aalto.fi/en/admission-services/scholarships-and-tuition-fees", DATE_MAJ),
            ("Politecnico di Milano", "Établissement", "Polimi Merit-Based Scholarships", "Bourse au mérite", "Exonération des frais + allocation possible", "Étudiants internationaux d'excellence admis en Laurea Magistrale", "Non", "https://www.polimi.it", DATE_MAJ),
            ("University of Luxembourg", "Établissement", "Guillaume Dupaix International Scholarship", "Bourse au mérite", "10 000 € / an (logement + allocation)", "Étudiants internationaux d'excellence admis en Master", "Non", "https://www.uni.lu", DATE_MAJ),
        ]

        for etab_nom, niveau, nom_disp, cat, montant, criteres, cumul, url, dmaj in etab_dispositifs:
            upsert_dispositif(
                conn,
                etab_ids[etab_nom],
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

        for table in ("pays", "etablissements", "dispositifs_financement"):
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"SELECT COUNT(*) FROM {table} -> {count}")


if __name__ == "__main__":
    seed_lot2()
    print(f"Base complète mise à jour : {DB_PATH}")
