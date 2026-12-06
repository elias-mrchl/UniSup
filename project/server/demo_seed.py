"""Indicative demo dataset: real EU institutions with approximate figures.

Loaded only into an empty `universities` table so the app is usable out of the box.
Figures are rounded estimates for demonstration, not official statistics; the UI
labels them as indicative. A real dataset can replace this module at any time.
"""

import sqlite3
from typing import Any

# Profession catalog: key -> (name_en, name_fr, sector_code)
PROFESSIONS = {
    "software_engineer": ("Software engineer", "Ingénieur·e logiciel", "tech"),
    "data_scientist": ("Data scientist", "Data scientist", "tech"),
    "web_developer": ("Web developer", "Développeur·se web", "tech"),
    "cybersecurity_analyst": ("Cybersecurity analyst", "Analyste en cybersécurité", "tech"),
    "mechanical_engineer": ("Mechanical engineer", "Ingénieur·e mécanique", "engineering"),
    "energy_engineer": ("Energy transition engineer", "Ingénieur·e transition énergétique", "engineering"),
    "civil_engineer": ("Civil engineer", "Ingénieur·e génie civil", "engineering"),
    "maintenance_technician": ("Industrial maintenance technician", "Technicien·ne de maintenance industrielle", "engineering"),
    "doctor": ("Medical doctor", "Médecin", "health"),
    "nurse": ("Nurse", "Infirmier·e", "health"),
    "biomedical_researcher": ("Biomedical researcher", "Chercheur·se biomédical", "health"),
    "financial_analyst": ("Financial analyst", "Analyste financier·e", "business"),
    "marketing_manager": ("Marketing manager", "Responsable marketing", "business"),
    "consultant": ("Management consultant", "Consultant·e en stratégie", "business"),
    "lawyer": ("Lawyer", "Avocat·e", "law"),
    "public_policy_officer": ("Public policy officer", "Chargé·e de politiques publiques", "law"),
    "teacher": ("Secondary school teacher", "Professeur·e de lycée", "education"),
    "ux_designer": ("UX/UI designer", "Designer UX/UI", "arts"),
    "architect": ("Architect", "Architecte", "arts"),
    "graphic_designer": ("Graphic designer", "Graphiste", "arts"),
    "research_scientist": ("Research scientist", "Chercheur·se scientifique", "science"),
    "environmental_scientist": ("Environmental scientist", "Expert·e en environnement", "science"),
}

# Each school: identity, admission figures, a few dynamic criteria, careers and partners.
# careers: (profession_key, example_employer, salary_start_eur, salary_5y_eur, employment_rate_6m)
SCHOOLS: list[dict[str, Any]] = [
    {
        "slug": "univ-lille", "name_en": "University of Lille", "name_fr": "Université de Lille",
        "cc": "FR", "city": "Lille", "cat": "public_university", "public": True,
        "acceptance": 62, "min_grade": 11.0, "tuition": 178, "web": "https://www.univ-lille.fr",
        "col": 750, "emp": 84, "salary": 30000, "lang": "local_only", "erasmus": 450, "intl": 12,
        "housing": True, "alternance": True, "satisfaction": 7.2, "vibe": "major_metropolis", "class": 180,
        "summary_en": "Large multidisciplinary public university in the heart of the Hauts-de-France region.",
        "summary_fr": "Grande université publique pluridisciplinaire au cœur des Hauts-de-France.",
        "careers": [("teacher", "Académie de Lille", 26000, 31000, 92), ("lawyer", "Cabinet Fidal", 32000, 45000, 78),
                    ("nurse", "CHU de Lille", 27000, 31000, 97)],
        "partners": [("KU Leuven", "BE"), ("Universidad Complutense de Madrid", "ES")],
    },
    {
        "slug": "sorbonne-universite", "name_en": "Sorbonne University", "name_fr": "Sorbonne Université",
        "cc": "FR", "city": "Paris", "cat": "public_university", "public": True,
        "acceptance": 24, "min_grade": 14.5, "tuition": 178, "web": "https://www.sorbonne-universite.fr",
        "col": 1250, "emp": 86, "salary": 33000, "lang": "local_only", "erasmus": 520, "intl": 20,
        "housing": False, "alternance": False, "satisfaction": 7.6, "vibe": "major_metropolis", "class": 220,
        "summary_en": "Research-intensive Paris university covering humanities, science and medicine.",
        "summary_fr": "Université parisienne de recherche en lettres, sciences et médecine.",
        "careers": [("doctor", "AP-HP", 42000, 70000, 98), ("research_scientist", "CNRS", 31000, 40000, 74),
                    ("teacher", "Académie de Paris", 26000, 31000, 90)],
        "partners": [("Humboldt-Universität zu Berlin", "DE"), ("Università di Bologna", "IT")],
    },
    {
        "slug": "centrale-lille", "name_en": "Centrale Lille Institute", "name_fr": "Centrale Lille",
        "cc": "FR", "city": "Villeneuve-d'Ascq", "cat": "engineering_school", "public": True,
        "acceptance": 14, "min_grade": 15.5, "tuition": 3500, "web": "https://centralelille.fr",
        "col": 700, "emp": 95, "salary": 43000, "lang": "bilingual", "erasmus": 160, "intl": 25,
        "housing": True, "alternance": True, "satisfaction": 8.1, "vibe": "mid_student_town", "class": 40,
        "summary_en": "Selective public engineering school with strong industry ties in northern France.",
        "summary_fr": "École d'ingénieurs publique sélective, très liée à l'industrie du Nord.",
        "careers": [("software_engineer", "OVHcloud", 42000, 58000, 94), ("energy_engineer", "EDF", 41000, 55000, 93),
                    ("consultant", "Capgemini Invent", 44000, 65000, 91)],
        "partners": [("TU Delft", "NL"), ("Politecnico di Milano", "IT")],
    },
    {
        "slug": "edhec", "name_en": "EDHEC Business School", "name_fr": "EDHEC Business School",
        "cc": "FR", "city": "Roubaix", "cat": "business_school", "public": False,
        "acceptance": 22, "min_grade": 14.0, "tuition": 14900, "web": "https://www.edhec.edu",
        "col": 700, "emp": 93, "salary": 45000, "lang": "english_taught", "erasmus": 290, "intl": 38,
        "housing": True, "alternance": True, "satisfaction": 8.0, "vibe": "major_metropolis", "class": 45,
        "summary_en": "Private business school in Lille-Roubaix, known for finance and entrepreneurship.",
        "summary_fr": "École de commerce privée à Lille-Roubaix, réputée en finance et entrepreneuriat.",
        "careers": [("financial_analyst", "BNP Paribas", 47000, 75000, 93), ("marketing_manager", "Decathlon", 40000, 58000, 90),
                    ("consultant", "Deloitte", 46000, 72000, 94)],
        "partners": [("ESADE", "ES"), ("Trinity College Dublin", "IE")],
    },
    {
        "slug": "iut-lille", "name_en": "IUT of Lille", "name_fr": "IUT de Lille",
        "cc": "FR", "city": "Villeneuve-d'Ascq", "cat": "applied_sciences", "public": True,
        "acceptance": 38, "min_grade": 12.0, "tuition": 178, "web": "https://www.iut.univ-lille.fr",
        "col": 700, "emp": 88, "salary": 27000, "lang": "local_only", "erasmus": 60, "intl": 6,
        "housing": True, "alternance": True, "satisfaction": 7.9, "vibe": "mid_student_town", "class": 28,
        "summary_en": "Three-year applied bachelor's degrees (BUT) with internships and work-study.",
        "summary_fr": "BUT en trois ans, très pratiques, avec stages et alternance.",
        "careers": [("web_developer", "Kiabi", 30000, 40000, 89), ("maintenance_technician", "Arcelor Mittal", 26000, 33000, 93),
                    ("marketing_manager", "Leroy Merlin", 29000, 38000, 85)],
        "partners": [("Hogeschool Gent", "BE")],
    },
    {
        "slug": "cesi-lille", "name_en": "CESI Engineering School (work-study)", "name_fr": "CESI École d'ingénieurs (alternance)",
        "cc": "FR", "city": "Lille", "cat": "vocational_alternance", "public": False,
        "acceptance": 55, "min_grade": 11.5, "tuition": 0, "web": "https://www.cesi.fr",
        "col": 750, "emp": 92, "salary": 36000, "lang": "local_only", "erasmus": 40, "intl": 5,
        "housing": False, "alternance": True, "satisfaction": 7.4, "vibe": "major_metropolis", "class": 25,
        "summary_en": "Work-study engineering track: the employer pays the tuition and a monthly wage.",
        "summary_fr": "Cursus ingénieur en alternance : l'entreprise paie la formation et un salaire.",
        "careers": [("maintenance_technician", "Bombardier", 33000, 42000, 95), ("software_engineer", "Worldline", 37000, 48000, 93)],
        "partners": [],
    },
    {
        "slug": "ensad-paris", "name_en": "École des Arts Décoratifs (EnsAD)", "name_fr": "École des Arts Décoratifs (EnsAD)",
        "cc": "FR", "city": "Paris", "cat": "art_conservatory", "public": True,
        "acceptance": 6, "min_grade": 14.0, "tuition": 480, "web": "https://www.ensad.fr",
        "col": 1250, "emp": 80, "salary": 28000, "lang": "local_only", "erasmus": 80, "intl": 15,
        "housing": False, "alternance": False, "satisfaction": 8.3, "vibe": "major_metropolis", "class": 20,
        "summary_en": "Public art and design school admitting students by competitive entrance exam.",
        "summary_fr": "École publique d'art et de design, admission sur concours.",
        "careers": [("graphic_designer", "Ubisoft", 30000, 42000, 78), ("ux_designer", "Doctolib", 38000, 52000, 84)],
        "partners": [("Aalto University", "FI")],
    },
    {
        "slug": "tu-delft", "name_en": "Delft University of Technology", "name_fr": "Université de technologie de Delft",
        "cc": "NL", "city": "Delft", "cat": "engineering_school", "public": True,
        "acceptance": 60, "min_grade": 14.0, "tuition": 2530, "web": "https://www.tudelft.nl",
        "col": 1100, "emp": 94, "salary": 46000, "lang": "english_taught", "erasmus": 300, "intl": 28,
        "housing": False, "alternance": False, "satisfaction": 8.0, "vibe": "mid_student_town", "class": 150,
        "summary_en": "Leading technical university, English-taught masters, strong in aerospace and civil engineering.",
        "summary_fr": "Université technique de premier plan, forte en aérospatiale et génie civil.",
        "careers": [("civil_engineer", "Arcadis", 44000, 60000, 93), ("software_engineer", "ASML", 52000, 72000, 96),
                    ("energy_engineer", "Shell", 50000, 70000, 92)],
        "partners": [("Centrale Lille", "FR"), ("Technische Universität München", "DE")],
    },
    {
        "slug": "uva", "name_en": "University of Amsterdam", "name_fr": "Université d'Amsterdam",
        "cc": "NL", "city": "Amsterdam", "cat": "public_university", "public": True,
        "acceptance": 50, "min_grade": 13.5, "tuition": 2530, "web": "https://www.uva.nl",
        "col": 1400, "emp": 88, "salary": 40000, "lang": "english_taught", "erasmus": 400, "intl": 30,
        "housing": False, "alternance": False, "satisfaction": 7.7, "vibe": "major_metropolis", "class": 120,
        "summary_en": "Large research university with many English-taught bachelor's programmes.",
        "summary_fr": "Grande université de recherche avec de nombreuses licences en anglais.",
        "careers": [("data_scientist", "Booking.com", 52000, 75000, 92), ("public_policy_officer", "European Medicines Agency", 42000, 56000, 80)],
        "partners": [("Sorbonne Université", "FR"), ("University of Copenhagen", "DK")],
    },
    {
        "slug": "ku-leuven", "name_en": "KU Leuven", "name_fr": "KU Leuven",
        "cc": "BE", "city": "Leuven", "cat": "public_university", "public": True,
        "acceptance": 80, "min_grade": 12.0, "tuition": 1100, "web": "https://www.kuleuven.be",
        "col": 900, "emp": 90, "salary": 38000, "lang": "bilingual", "erasmus": 480, "intl": 21,
        "housing": True, "alternance": False, "satisfaction": 8.0, "vibe": "mid_student_town", "class": 160,
        "summary_en": "Belgium's largest university, open admission with a demanding first year.",
        "summary_fr": "Plus grande université belge, accès ouvert mais première année exigeante.",
        "careers": [("biomedical_researcher", "UCB", 42000, 58000, 88), ("lawyer", "Linklaters Brussels", 45000, 70000, 85)],
        "partners": [("Université de Lille", "FR"), ("Universität Wien", "AT")],
    },
    {
        "slug": "tum", "name_en": "Technical University of Munich", "name_fr": "Université technique de Munich",
        "cc": "DE", "city": "München", "cat": "engineering_school", "public": True,
        "acceptance": 35, "min_grade": 14.5, "tuition": 300, "web": "https://www.tum.de",
        "col": 1300, "emp": 95, "salary": 55000, "lang": "bilingual", "erasmus": 350, "intl": 37,
        "housing": False, "alternance": False, "satisfaction": 8.2, "vibe": "major_metropolis", "class": 200,
        "summary_en": "Top German technical university, free for EU students apart from a semester fee.",
        "summary_fr": "Grande université technique allemande, gratuite pour les Européens hors frais de semestre.",
        "careers": [("mechanical_engineer", "BMW Group", 56000, 75000, 95), ("software_engineer", "Siemens", 55000, 74000, 95),
                    ("data_scientist", "Allianz", 57000, 80000, 93)],
        "partners": [("TU Delft", "NL"), ("Politecnico di Milano", "IT")],
    },
    {
        "slug": "hu-berlin", "name_en": "Humboldt University of Berlin", "name_fr": "Université Humboldt de Berlin",
        "cc": "DE", "city": "Berlin", "cat": "public_university", "public": True,
        "acceptance": 30, "min_grade": 13.5, "tuition": 630, "web": "https://www.hu-berlin.de",
        "col": 1050, "emp": 84, "salary": 42000, "lang": "local_only", "erasmus": 380, "intl": 18,
        "housing": False, "alternance": False, "satisfaction": 7.5, "vibe": "major_metropolis", "class": 140,
        "summary_en": "Historic research university in central Berlin, strong in humanities and life sciences.",
        "summary_fr": "Université historique au centre de Berlin, forte en sciences humaines et du vivant.",
        "careers": [("research_scientist", "Max Planck Society", 45000, 55000, 80), ("web_developer", "Zalando", 50000, 68000, 90)],
        "partners": [("Sorbonne Université", "FR")],
    },
    {
        "slug": "unibo", "name_en": "University of Bologna", "name_fr": "Université de Bologne",
        "cc": "IT", "city": "Bologna", "cat": "public_university", "public": True,
        "acceptance": 70, "min_grade": 12.0, "tuition": 2000, "web": "https://www.unibo.it",
        "col": 900, "emp": 78, "salary": 28000, "lang": "bilingual", "erasmus": 600, "intl": 9,
        "housing": False, "alternance": False, "satisfaction": 7.8, "vibe": "mid_student_town", "class": 180,
        "summary_en": "The oldest university in Europe, with fees adjusted to family income.",
        "summary_fr": "La plus ancienne université d'Europe, frais ajustés aux revenus familiaux.",
        "careers": [("lawyer", "Bonelli Erede", 30000, 48000, 72), ("mechanical_engineer", "Ducati", 32000, 45000, 88)],
        "partners": [("Sorbonne Université", "FR"), ("Universidade de Lisboa", "PT")],
    },
    {
        "slug": "polimi", "name_en": "Politecnico di Milano", "name_fr": "École polytechnique de Milan",
        "cc": "IT", "city": "Milano", "cat": "engineering_school", "public": True,
        "acceptance": 45, "min_grade": 14.0, "tuition": 3900, "web": "https://www.polimi.it",
        "col": 1200, "emp": 93, "salary": 33000, "lang": "bilingual", "erasmus": 330, "intl": 22,
        "housing": False, "alternance": False, "satisfaction": 7.9, "vibe": "major_metropolis", "class": 150,
        "summary_en": "Italy's leading school for engineering, architecture and design.",
        "summary_fr": "Référence italienne en ingénierie, architecture et design.",
        "careers": [("architect", "Renzo Piano Building Workshop", 30000, 45000, 85), ("ux_designer", "Pirelli", 32000, 46000, 88),
                    ("mechanical_engineer", "Ferrari", 36000, 52000, 92)],
        "partners": [("Centrale Lille", "FR"), ("Technische Universität München", "DE")],
    },
    {
        "slug": "ucm-madrid", "name_en": "Complutense University of Madrid", "name_fr": "Université Complutense de Madrid",
        "cc": "ES", "city": "Madrid", "cat": "public_university", "public": True,
        "acceptance": 65, "min_grade": 12.0, "tuition": 1300, "web": "https://www.ucm.es",
        "col": 1000, "emp": 74, "salary": 26000, "lang": "local_only", "erasmus": 500, "intl": 11,
        "housing": False, "alternance": False, "satisfaction": 7.1, "vibe": "major_metropolis", "class": 150,
        "summary_en": "One of Spain's largest public universities, broad choice of degrees.",
        "summary_fr": "L'une des plus grandes universités publiques d'Espagne, très large offre.",
        "careers": [("doctor", "Hospital Gregorio Marañón", 30000, 48000, 95), ("teacher", "Comunidad de Madrid", 25000, 30000, 82)],
        "partners": [("Université de Lille", "FR")],
    },
    {
        "slug": "esade", "name_en": "ESADE Business School", "name_fr": "ESADE Business School",
        "cc": "ES", "city": "Barcelona", "cat": "business_school", "public": False,
        "acceptance": 30, "min_grade": 14.0, "tuition": 22000, "web": "https://www.esade.edu",
        "col": 1150, "emp": 92, "salary": 42000, "lang": "english_taught", "erasmus": 170, "intl": 45,
        "housing": False, "alternance": False, "satisfaction": 8.1, "vibe": "major_metropolis", "class": 50,
        "summary_en": "Private business and law school in Barcelona with an international student body.",
        "summary_fr": "École privée de commerce et de droit à Barcelone, très internationale.",
        "careers": [("consultant", "McKinsey & Company", 55000, 90000, 94), ("marketing_manager", "Inditex", 36000, 52000, 90)],
        "partners": [("EDHEC Business School", "FR")],
    },
    {
        "slug": "ulisboa", "name_en": "University of Lisbon", "name_fr": "Université de Lisbonne",
        "cc": "PT", "city": "Lisboa", "cat": "public_university", "public": True,
        "acceptance": 60, "min_grade": 12.5, "tuition": 697, "web": "https://www.ulisboa.pt",
        "col": 950, "emp": 80, "salary": 22000, "lang": "local_only", "erasmus": 420, "intl": 14,
        "housing": False, "alternance": False, "satisfaction": 7.4, "vibe": "major_metropolis", "class": 120,
        "summary_en": "Portugal's largest university, low fees and a sunny, lively capital.",
        "summary_fr": "Plus grande université du Portugal, frais bas et capitale animée et ensoleillée.",
        "careers": [("software_engineer", "OutSystems", 28000, 42000, 90), ("environmental_scientist", "Galp", 24000, 34000, 78)],
        "partners": [("Università di Bologna", "IT")],
    },
    {
        "slug": "tcd", "name_en": "Trinity College Dublin", "name_fr": "Trinity College Dublin",
        "cc": "IE", "city": "Dublin", "cat": "public_university", "public": True,
        "acceptance": 33, "min_grade": 15.0, "tuition": 3000, "web": "https://www.tcd.ie",
        "col": 1500, "emp": 90, "salary": 40000, "lang": "english_taught", "erasmus": 200, "intl": 29,
        "housing": False, "alternance": False, "satisfaction": 7.8, "vibe": "major_metropolis", "class": 90,
        "summary_en": "Ireland's oldest university, teaching in English in a tech-driven job market.",
        "summary_fr": "Plus ancienne université irlandaise, en anglais, dans un bassin d'emploi tech.",
        "careers": [("software_engineer", "Stripe", 55000, 80000, 93), ("financial_analyst", "Citi", 45000, 68000, 90)],
        "partners": [("EDHEC Business School", "FR")],
    },
    {
        "slug": "ucph", "name_en": "University of Copenhagen", "name_fr": "Université de Copenhague",
        "cc": "DK", "city": "København", "cat": "public_university", "public": True,
        "acceptance": 40, "min_grade": 14.0, "tuition": 0, "web": "https://www.ku.dk",
        "col": 1350, "emp": 87, "salary": 52000, "lang": "bilingual", "erasmus": 300, "intl": 15,
        "housing": False, "alternance": False, "satisfaction": 8.0, "vibe": "major_metropolis", "class": 80,
        "summary_en": "Free for EU students; strong in life sciences, climate and social sciences.",
        "summary_fr": "Gratuite pour les Européens ; forte en sciences du vivant, climat et sciences sociales.",
        "careers": [("biomedical_researcher", "Novo Nordisk", 55000, 72000, 90), ("environmental_scientist", "Ørsted", 52000, 68000, 86)],
        "partners": [("University of Amsterdam", "NL")],
    },
    {
        "slug": "karolinska", "name_en": "Karolinska Institutet", "name_fr": "Institut Karolinska",
        "cc": "SE", "city": "Stockholm", "cat": "medical_health", "public": True,
        "acceptance": 10, "min_grade": 16.5, "tuition": 0, "web": "https://ki.se",
        "col": 1200, "emp": 96, "salary": 45000, "lang": "bilingual", "erasmus": 150, "intl": 25,
        "housing": False, "alternance": False, "satisfaction": 8.4, "vibe": "major_metropolis", "class": 60,
        "summary_en": "One of the world's leading medical universities, free for EU students.",
        "summary_fr": "L'une des meilleures universités de médecine au monde, gratuite pour les Européens.",
        "careers": [("doctor", "Karolinska University Hospital", 50000, 72000, 98), ("biomedical_researcher", "AstraZeneca", 48000, 65000, 90)],
        "partners": [("University of Copenhagen", "DK")],
    },
    {
        "slug": "aalto", "name_en": "Aalto University", "name_fr": "Université Aalto",
        "cc": "FI", "city": "Espoo", "cat": "public_university", "public": True,
        "acceptance": 25, "min_grade": 14.5, "tuition": 0, "web": "https://www.aalto.fi",
        "col": 1000, "emp": 91, "salary": 44000, "lang": "english_taught", "erasmus": 250, "intl": 20,
        "housing": True, "alternance": False, "satisfaction": 8.3, "vibe": "mid_student_town", "class": 50,
        "summary_en": "Technology, business and arts under one roof, with a renowned startup scene.",
        "summary_fr": "Technologie, commerce et arts réunis, avec un écosystème startup réputé.",
        "careers": [("ux_designer", "Supercell", 46000, 64000, 90), ("software_engineer", "Nokia", 46000, 62000, 92)],
        "partners": [("École des Arts Décoratifs", "FR")],
    },
    {
        "slug": "univie", "name_en": "University of Vienna", "name_fr": "Université de Vienne",
        "cc": "AT", "city": "Wien", "cat": "public_university", "public": True,
        "acceptance": 85, "min_grade": 11.5, "tuition": 50, "web": "https://www.univie.ac.at",
        "col": 1000, "emp": 82, "salary": 40000, "lang": "local_only", "erasmus": 450, "intl": 31,
        "housing": False, "alternance": False, "satisfaction": 7.4, "vibe": "major_metropolis", "class": 200,
        "summary_en": "Huge, nearly free public university in one of Europe's most liveable cities.",
        "summary_fr": "Immense université publique quasi gratuite, dans l'une des villes les plus agréables d'Europe.",
        "careers": [("public_policy_officer", "OSCE", 46000, 60000, 76), ("teacher", "Bildungsdirektion Wien", 38000, 45000, 88)],
        "partners": [("KU Leuven", "BE")],
    },
    {
        "slug": "uned", "name_en": "UNED Open University", "name_fr": "UNED, université à distance",
        "cc": "ES", "city": "Madrid", "cat": "open_online", "public": True,
        "acceptance": 98, "min_grade": 10.0, "tuition": 1000, "web": "https://www.uned.es",
        "col": 0, "emp": 70, "salary": 24000, "lang": "local_only", "erasmus": 30, "intl": 8,
        "housing": False, "alternance": False, "satisfaction": 6.9, "vibe": "rural_campus", "class": 300,
        "summary_en": "Distance-learning public university, a flexible path for career changes.",
        "summary_fr": "Université publique à distance, une voie souple pour se réorienter.",
        "careers": [("teacher", "Ministerio de Educación", 25000, 30000, 75), ("lawyer", "Garrigues", 28000, 42000, 70)],
        "partners": [],
    },
]


def _criteria_values(school: dict[str, Any]) -> dict[str, Any]:
    return {
        "tuition_annual_eur": school["tuition"],
        "total_annual_budget_eur": school["tuition"] + 12 * school["col"],
        "local_cost_of_living_eur": school["col"],
        "graduate_employment_rate_pct": school["emp"],
        "wanted_salary_start_eur": school["salary"],
        "instruction_language": school["lang"],
        "erasmus_bilateral_partners_count": school["erasmus"],
        "international_student_ratio_pct": school["intl"],
        "on_campus_housing_guaranteed": school["housing"],
        "alternance_available": school["alternance"],
        "student_satisfaction_score": school["satisfaction"],
        "city_size_vibe": school["vibe"],
        "typical_class_size": school["class"],
        "acceptance_rate_pct": school["acceptance"],
    }


def _insert_criteria_values(conn: sqlite3.Connection, uni_id: int, values: dict[str, Any]) -> None:
    defs = {
        r["code"]: r
        for r in conn.execute("SELECT id, code, value_type FROM criteria_definitions").fetchall()
    }
    for code, val in values.items():
        d = defs.get(code)
        if d is None or val is None:
            continue
        vtype = d["value_type"]
        conn.execute(
            """
            INSERT OR REPLACE INTO university_criteria_values
                (university_id, criterion_id, num_value, bool_value, text_value)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                uni_id,
                d["id"],
                float(val) if vtype == "numeric" else None,
                int(bool(val)) if vtype == "boolean" else None,
                str(val) if vtype in ("enum", "text") else None,
            ),
        )


def seed_demo_universities(conn: sqlite3.Connection) -> int:
    """Insert the demo schools when the directory is empty. Returns rows inserted."""
    existing = conn.execute("SELECT COUNT(*) FROM universities").fetchone()[0]
    if existing:
        return 0
    categories = {
        r["code"]: r["id"]
        for r in conn.execute("SELECT id, code FROM university_categories").fetchall()
    }
    inserted = 0
    for s in SCHOOLS:
        cat_id = categories.get(s["cat"])
        if cat_id is None:
            continue
        cur = conn.execute(
            """
            INSERT INTO universities
                (slug, name_en, name_fr, country_code, city, category_id, is_public,
                 acceptance_rate, min_grade, tuition_annual_eur, website, summary_en, summary_fr)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                s["slug"], s["name_en"], s["name_fr"], s["cc"], s["city"], cat_id,
                1 if s["public"] else 0, float(s["acceptance"]), float(s["min_grade"]),
                float(s["tuition"]), s["web"], s["summary_en"], s["summary_fr"],
            ),
        )
        uni_id = int(cur.lastrowid)
        _insert_criteria_values(conn, uni_id, _criteria_values(s))
        for prof_key, company, start, five_y, emp in s["careers"]:
            name_en, name_fr, sector = PROFESSIONS[prof_key]
            conn.execute(
                """
                INSERT INTO career_outcomes
                    (university_id, profession_en, profession_fr, sector, company_name,
                     salary_start_eur, salary_5y_eur, employment_rate_6m)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uni_id, name_en, name_fr, sector, company, start, five_y, emp),
            )
        for partner, partner_cc in s["partners"]:
            conn.execute(
                """
                INSERT INTO exchange_agreements (university_id, partner_name, partner_country, program_type)
                VALUES (?, ?, ?, 'Erasmus+')
                """,
                (uni_id, partner, partner_cc),
            )
        inserted += 1
    conn.commit()
    return inserted
