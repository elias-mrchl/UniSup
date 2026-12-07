# UniSup

[![CI](https://github.com/elias-mrchl/UniSup/actions/workflows/ci.yml/badge.svg)](https://github.com/elias-mrchl/UniSup/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**Plateforme open-source d’orientation universitaire européenne et de valorisation des données Parcoursup.**

UniSup aide un·e étudiant·e résidant partout dans l’Union européenne (+ CH, NO, IS, LI) à découvrir des formations et des établissements adaptés à ses critères (distance, domaine d’études, budget, statut public/privé, niveau académique), en combinant les données ouvertes de **Parcoursup** et les registres européens (**ETER**, **OpenAlex**, **Wikidata**, **GeoNames**).

> 📄 **Documentation technique complète** : [`project/README.md`](project/README.md)  
> 🏛️ **Note de présentation secteur public / beta.gouv.fr** : [`project/docs/PITCH_GOV.md`](project/docs/PITCH_GOV.md)  
> 📊 **Sources de données & licences** : [`project/data/NOTICE.md`](project/data/NOTICE.md)

---

## Fonctionnalités principales

- **Moteur d’appariement transparent en C11** (`project/c_engine/search_engine.c`) :
  - Prise en compte des valeurs manquantes sans pénalité artificielle (score recentré par la couverture `coverage`).
  - Probabilité d’admission logistique affichée uniquement lorsque les données officielles existent (`null` sinon).
  - Calcul de distance géographique réelle sur ~59 000–64 000 localités européennes.
- **Intégration Open Data Parcoursup** (`project/server/gov_api_service.py`) via `data.enseignementsup-recherche.gouv.fr` (Licence Ouverte 2.0).
- **Interface multilingue (24 langues officielles de l’UE)**, responsive bureau et mobile, sans framework lourd.
- **Espaces dédiés** : liste de vœux / candidatures étudiantes (avec consentement explicite), espace établissement (`/school`), messagerie (`/messages`), console d’administration (`/admin`).
- **Tuteur IA optionnel** (`OpenRouter` / `Gemini`) avec minimisation des données envoyées et mode démo hors-ligne.

---

## Démarrage rapide

### En local (Python 3.10+ et `gcc`)

```bash
pip install -r project/requirements.txt
python3 -m project.server
# Ouvrir http://127.0.0.1:8000
```

### Avec Docker

```bash
docker build -t unisup .
docker run --rm -p 8000:8000 unisup
# Ouvrir http://127.0.0.1:8000
```

### Tests

```bash
make -C project/c_engine test
python3 -m unittest discover -s project/tests
python3 -m unittest discover -s project/tests/security
```

---

## Licence, Contribution & Sécurité

- Code source : licence **MIT** ([`LICENSE`](LICENSE)).
- Données ouvertes : CC0 1.0, CC BY 4.0 et Licence Ouverte 2.0 ([`project/data/NOTICE.md`](project/data/NOTICE.md)).
- Guide de contribution : [`CONTRIBUTING.md`](CONTRIBUTING.md) et exemple de configuration [`.env.example`](.env.example).
- Politique de sécurité et protection des données : [`SECURITY.md`](SECURITY.md).
