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
_COUNTRY_UK = "Royaume-Uni"
_COUNTRY_NO = "Norvège"
_COUNTRY_CZ = "République tchèque"
_COUNTRY_GR = "Grèce"
_COUNTRY_SI = "Slovénie"
_FREE_TUITION = "0 € de frais de scolarité"
_WAIVER_EU = "Exonération des frais de scolarité (UE/EEE/Suisse)"


def seed_lot2() -> None:
    init_db()
    with get_connection() as conn:
        # ------------------------------------------------------------------
        # 1. PAYS (Lot 2 : reste de l'Espace Européen de l'Enseignement Supérieur)
        # ------------------------------------------------------------------
        pays_specs = [
            (_COUNTRY_UK, False, 1400),
            ("Irlande", True, 1300),
            ("Belgique", True, 1000),
            ("Danemark", True, 1150),
            ("Autriche", True, 1050),
            ("Finlande", True, 950),
            (_COUNTRY_NO, True, 1250),
            ("Espagne", True, 900),
            ("Italie", True, 950),
            ("Portugal", True, 800),
            ("Pologne", True, 650),
            (_COUNTRY_CZ, True, 700),
            ("Hongrie", True, 650),
            (_COUNTRY_GR, True, 700),
            ("Roumanie", True, 600),
            ("Estonie", True, 750),
            ("Lituanie", True, 650),
            ("Lettonie", True, 650),
            (_COUNTRY_SI, True, 700),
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
            (_COUNTRY_UK, _NAT_AID, "Public", None, "https://study-uk.britishcouncil.org"),
            (_COUNTRY_UK, "University of Oxford", "Public", None, "https://www.ox.ac.uk"),
            (_COUNTRY_UK, "Imperial College London", "Public", None, "https://www.imperial.ac.uk"),
            # Irlande
            ("Irlande", _NAT_AID, "Public", 3000.0, "https://www.educationinireland.com"),
            ("Irlande", "Trinity College Dublin", "Public", None, "https://www.tcd.ie"),
            # Belgique
            ("Belgique", _NAT_AID, "Public", 835.0, "https://www.studyinbelgium.be"),
            ("Belgique", "KU Leuven", "Public", 1116.0, "https://www.kuleuven.be"),
            ("Belgique", "Université catholique de Louvain (UCLouvain)", "Public", 835.0, "https://uclouvain.be"),
            # Danemark
            ("Danemark", _NAT_AID, "Public", 0.0, "https://studyindenmark.dk"),
            ("Danemark", "Technical University of Denmark (DTU)", "Public", 0.0, "https://www.dtu.dk"),
            # Autriche
            ("Autriche", _NAT_AID, "Public", 0.0, "https://studyinaustria.at"),
            ("Autriche", "TU Wien (Vienna University of Technology)", "Public", 0.0, "https://www.tuwien.at"),
            # Finlande
            ("Finlande", _NAT_AID, "Public", 0.0, "https://www.studyinfinland.fi"),
            ("Finlande", "Aalto University", "Public", 0.0, "https://www.aalto.fi"),
            # Norvège
            (_COUNTRY_NO, _NAT_AID, "Public", 0.0, "https://studyinnorway.no"),
            (_COUNTRY_NO, "NTNU (Norwegian University of Science and Technology)", "Public", 0.0, "https://www.ntnu.edu"),
            # Espagne
            ("Espagne", _NAT_AID, "Public", None, "https://www.universidades.gob.es"),
            ("Espagne", "Universitat Politècnica de Catalunya (UPC)", "Public", None, "https://www.upc.edu"),
            ("Espagne", "Universidad Politécnica de Madrid (UPM)", "Public", None, "https://www.upm.es"),
            # Italie
            ("Italie", _NAT_AID, "Public", None, "https://studyinitaly.esteri.it"),
            ("Italie", "Politecnico di Milano", "Public", None, "https://www.polimi.it"),
            ("Italie", "Politecnico di Torino", "Public", None, "https://www.polito.it"),
            # Portugal
            ("Portugal", _NAT_AID, "Public", 697.0, "https://www.study-research.pt"),
            ("Portugal", "Universidade de Lisboa (Técnico Lisboa)", "Public", 697.0, "https://tecnico.ulisboa.pt"),
            # Pologne
            ("Pologne", _NAT_AID, "Public", 0.0, "https://study.gov.pl"),
            ("Pologne", "Warsaw University of Technology", "Public", 0.0, "https://www.pw.edu.pl"),
            # République tchèque
            (_COUNTRY_CZ, _NAT_AID, "Public", 0.0, "https://www.studyin.cz"),
            (_COUNTRY_CZ, "Czech Technical University in Prague (CTU)", "Public", 0.0, "https://www.cvut.cz"),
            # Hongrie
            ("Hongrie", _NAT_AID, "Public", None, "https://studyinhungary.hu"),
            ("Hongrie", "Budapest University of Technology and Economics (BME)", "Public", None, "https://www.bme.hu"),
            # Grèce
            (_COUNTRY_GR, _NAT_AID, "Public", 0.0, "https://studyingreece.edu.gr"),
            (_COUNTRY_GR, "National Technical University of Athens (NTUA)", "Public", 0.0, "https://www.ntua.gr"),
            # Roumanie
            ("Roumanie", _NAT_AID, "Public", None, "https://studyinromania.gov.ro"),
            ("Roumanie", "University Politehnica of Bucharest", "Public", None, "https://upb.ro"),
            # Estonie
            ("Estonie", _NAT_AID, "Public", 0.0, "https://www.studyinestonia.ee"),
            ("Estonie", "Tallinn University of Technology (TalTech)", "Public", 0.0, "https://taltech.ee"),
            # Lituanie
            ("Lituanie", _NAT_AID, "Public", None, "https://studyin.lt"),
            ("Lituanie", "Vilnius Gediminas Technical University (VILNIUS TECH)", "Public", None, "https://vilniustech.lt"),
            # Lettonie
            ("Lettonie", _NAT_AID, "Public", None, "https://www.studyinlatvia.lv"),
            ("Lettonie", "Riga Technical University (RTU)", "Public", None, "https://www.rtu.lv"),
            # Slovénie
            (_COUNTRY_SI, _NAT_AID, "Public", 0.0, "https://studyinslovenia.si"),
            (_COUNTRY_SI, "University of Ljubljana", "Public", 0.0, "https://www.uni-lj.si"),
            # Slovaquie
            ("Slovaquie", _NAT_AID, "Public", 0.0, "https://www.studyinslovakia.saia.sk"),
            ("Slovaquie", "Slovak University of Technology in Bratislava (STU)", "Public", 0.0, "https://www.stuba.sk"),
            # Croatie
            ("Croatie", _NAT_AID, "Public", None, "https://www.studyincroatia.hr"),
            ("Croatie", "University of Zagreb", "Public", None, "https://www.unizg.hr"),
            # Bulgarie
            ("Bulgarie", _NAT_AID, "Public", None, "https://www.mon.bg"),
            ("Bulgarie", "Technical University of Sofia", "Public", None, "https://tu-sofia.bg"),
            # Luxembourg
            ("Luxembourg", _NAT_AID, "Public", 400.0, "https://mengstudien.public.lu"),
            ("Luxembourg", "University of Luxembourg", "Public", 400.0, "https://www.uni.lu"),
            # Islande
            ("Islande", _NAT_AID, "Public", 0.0, "https://studyiniceland.is"),
            ("Islande", "University of Iceland", "Public", 0.0, "https://english.hi.is"),
            # Malte
            ("Malte", _NAT_AID, "Public", 0.0, "https://www.um.edu.mt"),
            # Chypre
            ("Chypre", _NAT_AID, "Public", 0.0, "https://www.ucy.ac.cy"),
        ]

        national_ids = {}
        etab_ids = {}
        for pays_nom, nom, typ, frais, url in etab_specs:
            eid = upsert_etablissement(conn, pays_ids[pays_nom], nom, typ, frais, url)
            if nom == _NAT_AID:
                national_ids[pays_nom] = eid
            else:
                etab_ids[nom] = eid

        # ------------------------------------------------------------------
        # 3. DISPOSITIFS DE FINANCEMENT (Européen / National / Établissement)
        # ------------------------------------------------------------------
        # Aides nationales spécifiques
        national_dispositifs = [
            (_COUNTRY_UK, "National", "Chevening Scholarships", _TYPE_MERIT, "Frais de scolarité + allocation mensuelle + voyage", "Diplômés internationaux (Master 1 an) avec potentiel de leadership", "Non", "https://www.chevening.org", DATE_MAJ),
            (_COUNTRY_UK, "National", "Turing Scheme", _TYPE_MOBILITY, None, "Étudiants inscrits au Royaume-Uni en mobilité internationale", "Oui", "https://www.turing-scheme.org.uk", DATE_MAJ),
            ("Irlande", "National", "SUSI Student Grant", _TYPE_SOCIAL, None, "Résidents UE/EEE en Irlande selon revenus du foyer", "Partiel", "https://www.susi.ie", DATE_MAJ),
            ("Irlande", "National", "Government of Ireland International Education Scholarships", _TYPE_MERIT, "10 000 € / an + exonération des frais", "Étudiants hors-UE/EEE admis en Master ou Doctorat en Irlande", "Non", "https://hea.ie", DATE_MAJ),
            ("Belgique", "National", "Bourses d'études Fédération Wallonie-Bruxelles / Vlaamse Overheid", _TYPE_SOCIAL, None, "Étudiants UE répondant aux critères de résidence et de revenus", "Oui", "https://www.studyinbelgium.be", DATE_MAJ),
            ("Danemark", "National", "SU (Statens Uddannelsesstøtte)", _TYPE_SOCIAL, None, "Citoyens danois ou citoyens UE/EEE travaillant >= 10-12h/semaine au Danemark", "Partiel", "https://www.su.dk", DATE_MAJ),
            ("Danemark", "National", _WAIVER_EU, _TYPE_WAIVER, _FREE_TUITION, "Citoyens UE/EEE/Suisse dans les universités publiques danoises", "Oui", "https://studyindenmark.dk", DATE_MAJ),
            ("Autriche", "National", "OeAD Scholarships (Ernst Mach / Franz Werfel)", _TYPE_MERIT, None, "Étudiants et chercheurs internationaux en Autriche", "Non", "https://oead.at", DATE_MAJ),
            ("Finlande", "National", _WAIVER_EU, _TYPE_WAIVER, _FREE_TUITION, "Citoyens UE/EEE/Suisse dans les universités publiques finlandaises", "Oui", "https://www.studyinfinland.fi", DATE_MAJ),
            (_COUNTRY_NO, "National", "Lånekassen (Bourse & Prêt d'État)", "Prêt garanti", None, "Citoyens norvégiens ou UE/EEE sous conditions de résidence/travail", "Partiel", "https://lanekassen.no", DATE_MAJ),
            (_COUNTRY_NO, "National", _WAIVER_EU, _TYPE_WAIVER, _FREE_TUITION, "Citoyens UE/EEE/Suisse dans les universités publiques norvégiennes", "Oui", "https://studyinnorway.no", DATE_MAJ),
            ("Espagne", "National", "Becas del Ministerio de Educación (MEFP)", _TYPE_SOCIAL, None, "Résidents UE en Espagne selon critères académiques et de revenus", "Partiel", "https://www.becaseducacion.gob.es", DATE_MAJ),
            ("Italie", "National", "Bourses régionales DSU (Diritto allo Studio Universitario)", _TYPE_SOCIAL, "Exonération frais + logement/repas + bourse selon ISEE", "Étudiants de toutes nationalités selon revenu familial (ISEE)", "Non", "https://studyinitaly.esteri.it", DATE_MAJ),
            ("Portugal", "National", "Bolsas de Estudo DGES", _TYPE_SOCIAL, None, "Étudiants inscrits au Portugal répondant aux critères sociaux DGES", "Oui", "https://www.dges.gov.pt", DATE_MAJ),
            ("Pologne", "National", "NAWA Scholarships (Banach / Anders)", _TYPE_MERIT, None, "Étudiants internationaux admis en Pologne selon programme NAWA", "Non", "https://nawa.gov.pl", DATE_MAJ),
            (_COUNTRY_CZ, "National", "Exonération des frais (programmes en langue tchèque)", _TYPE_WAIVER, _FREE_TUITION, "Toutes nationalités pour les cursus enseignés en tchèque dans le public", "Oui", "https://www.studyin.cz", DATE_MAJ),
            ("Hongrie", "National", "Stipendium Hungaricum", _TYPE_MERIT, "Exonération frais + allocation mensuelle + logement", "Étudiants internationaux issus des pays partenaires", "Non", "https://stipendiumhungaricum.hu", DATE_MAJ),
            (_COUNTRY_GR, "National", "IKY State Scholarships", _TYPE_MERIT, None, "Étudiants grecs et internationaux selon appels à candidatures IKY", "Non", "https://www.iky.gr", DATE_MAJ),
            ("Roumanie", "National", "Bourses du Ministère des Affaires Étrangères (MAE)", _TYPE_MERIT, "Exonération frais + allocation mensuelle", "Étudiants hors-UE admis en Roumanie", "Non", "https://scholarships.studyinromania.gov.ro", DATE_MAJ),
            ("Estonie", "National", "Dora Plus / Education and Youth Board Scholarships", _TYPE_MERIT, None, "Étudiants internationaux en Master ou Doctorat en Estonie", "Partiel", "https://www.studyinestonia.ee", DATE_MAJ),
            ("Lituanie", "National", "Lithuanian State Scholarships", _TYPE_MERIT, None, "Étudiants internationaux pour Master ou séjours de recherche", "Non", "https://studyin.lt", DATE_MAJ),
            ("Lettonie", "National", "Latvian State Scholarships", _TYPE_MERIT, None, "Étudiants et chercheurs de pays partenaires", "Non", "https://www.viaa.gov.lv", DATE_MAJ),
            (_COUNTRY_SI, "National", "Exonération des frais de scolarité (UE/EEE)", _TYPE_WAIVER, "0 € de frais de scolarité (Licence/Master temps plein)", "Citoyens UE/EEE dans les universités publiques slovènes", "Oui", "https://studyinslovenia.si", DATE_MAJ),
            ("Slovaquie", "National", "National Scholarship Programme (NSP)", _TYPE_MOBILITY, None, "Étudiants et doctorants internationaux en mobilité en Slovaquie", "Partiel", "https://www.scholarships.sk", DATE_MAJ),
            ("Croatie", "National", "Bourses d'État croates (MZO)", _TYPE_SOCIAL, None, "Étudiants inscrits en Croatie selon critères socio-économiques", "Partiel", "https://mzo.gov.hr", DATE_MAJ),
            ("Bulgarie", "National", "Bourses gouvernementales bulgares", _TYPE_SOCIAL, None, "Étudiants inscrits dans les universités publiques bulgares", "Partiel", "https://www.mon.bg", DATE_MAJ),
            ("Luxembourg", "National", "AideFi (Aide financière de l'État pour études supérieures)", _TYPE_SOCIAL, None, "Résidents luxembourgeois ou enfants de travailleurs frontaliers", "Partiel", "https://mengstudien.public.lu", DATE_MAJ),
            ("Islande", "National", "Menntasjóður námsmanna (Prêt étudiant d'État)", "Prêt garanti", None, "Citoyens islandais et résidents UE/EEE éligibles", "Partiel", "https://www.menntasjodur.is", DATE_MAJ),
            ("Malte", "National", "Stipends & Maintenance Grants (Malta)", _TYPE_SOCIAL, None, "Citoyens maltais et résidents UE éligibles", "Oui", "https://education.gov.mt", DATE_MAJ),
            ("Chypre", "National", "Cyprus State Scholarship Foundation (IKYK)", _TYPE_MERIT, None, "Citoyens chypriotes et UE selon critères académiques et sociaux", "Partiel", "https://www.ikyk.org.cy", DATE_MAJ),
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
                    _TYPE_MOBILITY,
                    "250 € à 600 € / mois selon destination",
                    "Étudiants inscrits dans un établissement titulaire de la charte ECHE",
                    "Oui",
                    "https://erasmus-plus.ec.europa.eu",
                    DATE_MAJ,
                )

        etab_dispositifs = [
            ("University of Oxford", _LEVEL_INST, "Clarendon Fund Scholarships", _TYPE_MERIT, "Frais de scolarité complets + allocation de vie", "Excellence académique pour les candidats Graduate (Master/DPhil)", "Non", "https://www.ox.ac.uk/clarendon", DATE_MAJ),
            ("Imperial College London", _LEVEL_INST, "Imperial President's PhD Scholarships", _TYPE_MERIT, "Frais de scolarité complets + allocation annuelle", "Candidats doctorants d'excellence à Imperial College London", "Non", "https://www.imperial.ac.uk", DATE_MAJ),
            ("KU Leuven", _LEVEL_INST, "Science@Leuven Scholarship", _TYPE_MERIT, "Jusqu'à 12 000 € / an", "Étudiants internationaux d'excellence admis en Master à la Faculté des Sciences", "Non", "https://wet.kuleuven.be/english/scienceatleuvenscholarship", DATE_MAJ),
            ("Aalto University", _LEVEL_INST, "Aalto University Scholarship Programme (Hors-UE)", _TYPE_WAIVER, "Exonération de 50% ou 100% des frais de scolarité", "Étudiants hors-UE/EEE soumis aux frais de scolarité à Aalto", "Non", "https://www.aalto.fi/en/admission-services/scholarships-and-tuition-fees", DATE_MAJ),
            ("Politecnico di Milano", _LEVEL_INST, "Polimi Merit-Based Scholarships", _TYPE_MERIT, "Exonération des frais + allocation possible", "Étudiants internationaux d'excellence admis en Laurea Magistrale", "Non", "https://www.polimi.it", DATE_MAJ),
            ("University of Luxembourg", _LEVEL_INST, "Guillaume Dupaix International Scholarship", _TYPE_MERIT, "10 000 € / an (logement + allocation)", "Étudiants internationaux d'excellence admis en Master", "Non", "https://www.uni.lu", DATE_MAJ),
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
