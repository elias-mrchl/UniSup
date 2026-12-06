# UniSup : orientation dans l'enseignement supérieur européen

UniSup aide un·e élève ou un·e étudiant·e à trouver un établissement d'enseignement supérieur **partout dans
l'Union européenne** (plus la Suisse, la Norvège, l'Islande, le Liechtenstein et le Royaume-Uni). Le site
compare environ 3 200 établissements, estime les chances d'admission, calcule les vraies distances depuis la
ville de l'élève et affiche les formations françaises de Parcoursup.

Projet étudiant réalisé à Epitech. Sans lien avec Parcoursup ni avec les établissements présentés.

> **Vous voulez utiliser le site ?** Lisez le [guide utilisateur](docs/user-guide.md).
> Ce README s'adresse à ceux qui installent, font tourner ou modifient UniSup.

![Page d'accueil d'UniSup](docs/images/01-accueil.jpg)

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Architecture](#architecture)
- [Installation et lancement](#installation-et-lancement)
- [Configuration](#configuration)
- [Comptes et rôles](#comptes-et-rôles)
- [Tests](#tests)
- [Données](#données)
- [Algorithme de suggestion](#algorithme-de-suggestion)
- [Tuteur IA](#tuteur-ia)
- [Espace école, messagerie et mise en avant](#espace-école-messagerie-et-mise-en-avant)
- [API](#api)
- [Affichage mobile](#affichage-mobile)
- [Arborescence](#arborescence)
- [Licences des données](#licences-des-données)

## Fonctionnalités

| Pour qui | Ce que UniSup propose |
|----------|-----------------------|
| Élèves et étudiant·es | Questionnaire guidé (mode *Liste* ou *Swipe*, 23 questions), suggestions classées, explorateur simple et détaillé, carte, fiche de chaque établissement, chances d'admission, liste de souhaits, tuteur IA, messagerie avec les écoles |
| Écoles | Espace école : liste des candidat·es avec filtres, profil et adéquation au programme, décision (accepter, refuser, rouvrir), messagerie, mise en avant « Sponsorisé » avec statistiques |
| Administrateurs | Console : statistiques, synchronisation Parcoursup, gestion des universités, des critères, des utilisateurs et rôles, création des comptes école |

L'interface existe en 24 langues de l'UE, en thème clair ou sombre, et s'adapte au téléphone.

## Architecture

```
Navigateur (SPA en JavaScript sans framework, Leaflet pour la carte)
        │  HTTP / JSON
        ▼
Serveur Python (http.server, sans framework)  ──►  SQLite (project/data/unisup.db)
        │  ctypes
        ▼
Moteur de recherche en C11 (project/build/libunisup_search.so)
```

- **Back-end** : Python 3.10+ et la bibliothèque standard, plus `requests` pour les appels sortants
  (Parcoursup, OpenRouter, Gemini).
- **Moteur** : `project/c_engine/search_engine.c`, compilé en bibliothèque partagée et appelé par `ctypes`. Il
  calcule les scores de correspondance et les probabilités d'admission.
- **Front-end** : une application monopage servie par le même serveur (`project/client/index.html`,
  `project/client/js/app.js` et ses modules). Aucune étape de build.

## Installation et lancement

Prérequis : Python 3.10 ou plus récent et `gcc` pour le moteur C.

Depuis la racine du dépôt :

```bash
pip install -r project/requirements.txt
```

```bash
python3 -m project.server
```

Le site est alors sur <http://localhost:8000>. Au premier démarrage, le serveur :

1. crée la base SQLite `project/data/unisup.db` ;
2. importe les établissements de démonstration et le registre européen (quelques secondes) ;
3. compile `project/build/libunisup_search.so` si elle n'existe pas encore.

Si le port 8000 est pris :

```bash
UNISUP_PORT=8010 python3 -m project.server
```

**Windows** : `python3` s'appelle souvent `python` ou `py`. Sans `gcc`, le site et la connexion fonctionnent mais
les recherches répondent 503. Utilisez WSL, ou installez MinGW/MSYS2.

Pour repartir d'une base vide, arrêtez le serveur et supprimez `project/data/unisup.db`.

## Configuration

Les variables se lisent dans l'environnement. Au démarrage, `main()` charge aussi un fichier `.env` à la racine du
dépôt puis dans `project/.env` (les variables déjà définies dans le shell restent prioritaires). Les fichiers
`.env` sont ignorés par git.

| Variable | Défaut | Rôle |
|----------|--------|------|
| `UNISUP_HOST` | `0.0.0.0` | Adresse d'écoute |
| `UNISUP_PORT` | `8000` | Port d'écoute |
| `UNISUP_DB_PATH` | `project/data/unisup.db` | Fichier SQLite |
| `UNISUP_C_LIB_PATH` | `project/build/libunisup_search.so` | Bibliothèque du moteur C |
| `UNISUP_TOKEN_TTL` | `604800` (7 jours) | Durée de validité d'une session, en secondes |
| `UNISUP_ADMIN_EMAIL`, `UNISUP_ADMIN_PASSWORD` | vides | Crée ou met à jour un compte administrateur au démarrage |
| `OPENROUTER_API_KEY` | vide | Clé du tuteur IA via OpenRouter (prioritaire si présente) |
| `OPENROUTER_MODEL` | `openai/gpt-4o-mini` | Modèle OpenRouter |
| `GEMINI_API_KEY` | vide | Clé du tuteur IA via Google Gemini |
| `GEMINI_MODEL` | `gemini-flash-lite-latest` | Modèle Gemini |

Exemple de `.env` :

```dotenv
UNISUP_ADMIN_EMAIL=admin@example.com
UNISUP_ADMIN_PASSWORD=un-mot-de-passe-solide
OPENROUTER_API_KEY=sk-or-...
```

## Comptes et rôles

| Rôle | Comment l'obtenir |
|------|-------------------|
| `student` | Inscription libre sur `/register` (mot de passe de 6 caractères minimum) |
| `admin` | Variables `UNISUP_ADMIN_EMAIL` / `UNISUP_ADMIN_PASSWORD`, ou la commande ci-dessous. Un admin peut ensuite promouvoir d'autres comptes dans la console |
| `school` | **Uniquement** depuis la console d'administration, onglet *Comptes école* |

Créer le premier administrateur en ligne de commande :

```bash
python3 -m project.server.admin_service admin@example.com un-mot-de-passe-solide
```

Un compte école est rattaché à une seule université. Il n'y a ni inscription libre ni commande pour en créer, et
le rôle ne peut pas être attribué en modifiant un utilisateur : n'importe qui pourrait se faire passer pour une
université. L'admin choisit l'université, saisit l'email de contact et un mot de passe initial (10 caractères
minimum, le bouton *Générer* en propose un) puis transmet ces identifiants à l'école.

Pour une démonstration, une fois qu'un compte école existe, cette commande ajoute six candidat·es fictif·ves et
quelques messages (elle refuse de tourner pour une université sans compte école) :

```bash
python3 -m project.server.school_demo --university tu-munich
```

L'option `--university` attend le *slug* de l'université (par exemple `universite-claude-bernard-lyon-1`).

La route `/dev/demo` propose une visite guidée pour présenter le site : elle connecte un élève de démonstration,
raccourcit le questionnaire à six questions préremplies et ajoute une barre *Précédent / Suivant / Recommencer /
Quitter* au-dessus des vraies pages.

## Tests

```bash
make -C project/c_engine test
```

```bash
python3 -m pytest project/tests
```

Le premier lance les tests unitaires du moteur C, le second les tests du back-end, du moteur via `ctypes`, de
l'internationalisation, des fichiers du front-end et de sécurité (`project/tests/security/`). La plupart des tests
utilisent `create_server(..., seed_universities=False)` et partent donc d'un annuaire vide ; `main()` passe `True`.

## Données

`project/data/eu_universities.json.gz` (environ 3 200 établissements de l'UE, de l'AELE et du Royaume-Uni) et
`project/data/eu_places.json.gz` (environ 64 000 villes) sont livrés avec le dépôt. La liste vient d'OpenAlex,
recoupée avec ETER, le registre officiel européen : ETER ajoute les établissements absents ou mal classés dans
OpenAlex, et fournit le statut public/privé et les effectifs.

Ils sont importés au démarrage par `project/server/eu_registry.py`, de façon idempotente :

- un établissement déjà présent (données de démonstration, Parcoursup) est reconnu par pays, mots du nom,
  sigle + ville et distance, puis seulement *enrichi* (coordonnées, identifiants, profil de recherche) ;
- tous les autres sont insérés avec `source = 'eu_register'` ;
- ce que les sources ne publient pas reste inconnu, et chaque ligne le dit : `has_admission_data`,
  `tuition_is_estimate`, `sector_known`. Les frais estimés sont des montants indicatifs par pays
  (`project/server/countries.py`), affichés avec un `~`.

Les formations françaises (onglet *Formations en France*) sont lues en direct sur l'open data Parcoursup
(data.enseignementsup-recherche.gouv.fr) ; l'admin peut aussi les synchroniser dans la base depuis la console.

Reconstruire les fichiers (accès réseau à api.openalex.org, query.wikidata.org, zenodo.org et
raw.githubusercontent.com nécessaire) :

```bash
python3 project/tools/build_eu_dataset.py fetch-openalex
python3 project/tools/build_eu_dataset.py fetch-places
python3 project/tools/build_eu_dataset.py fetch-eter          # ~80 Mo, registre officiel
python3 project/tools/build_eu_dataset.py fetch-wikidata      # facultatif, ~10 min (1 requête/min)
python3 project/tools/build_eu_dataset.py build
python3 project/tools/build_eu_dataset.py fetch-fields        # facultatif : répartition des domaines non biaisée
python3 project/tools/build_eu_dataset.py build
```

Les téléchargements bruts sont mis en cache dans `project/build/raw/` (ignoré par git).

## Algorithme de suggestion

1. **Candidats** : tout le registre, réduit seulement par les filtres explicites (catégorie, pays, texte,
   diplôme). La recherche texte ignore les accents et porte sur des mots entiers (`project/server/textnorm.py`) :
   « nice » ne trouve pas « Venice ».
2. **Localisation** : la ville de l'élève est retrouvée dans le répertoire des villes (ou donnée en coordonnées).
   Une limite `max_distance_km` utilise la vraie distance orthodromique ; les villes visées deviennent des points
   d'ancrage. Le *score de localisation* vaut 100 jusqu'à 30 km puis décroît exponentiellement (1/e à 400 km).
3. **Pseudo-critères** : la localisation et l'adéquation au domaine d'études sont passées au moteur C comme des
   critères numériques pondérés ordinaires. L'adéquation au domaine combine la part de la recherche de
   l'établissement dans ce domaine, son volume absolu, la catégorie de l'établissement et des mots-clés des
   programmes et du nom.
4. **Moteur C** (`project/c_engine/search_engine.c`) :
   - une valeur manquante est *inconnue* : elle passe les bornes numériques et vaut 50 ;
   - le score est ramené vers 50 selon la couverture (poids connus / poids total), si bien qu'un établissement peu
     documenté ne peut ni gagner ni perdre parce que personne n'a rempli sa fiche ; la `coverage` est renvoyée ;
   - la probabilité d'admission est une fonction logistique de l'écart entre la moyenne de l'élève et la moyenne
     minimale habituelle ; elle n'est donnée que si l'établissement publie des données d'admission (`null`
     sinon) ;
   - classement = score de préférences + au plus ±4 points d'a priori recherche/taille + un facteur de réalisme
     qui fait descendre (sans jamais les cacher) les établissements où la probabilité d'admission est sous 30 % ;
   - des frais estimés ne sont écartés par le budget que s'ils le dépassent de plus de 25 %.
5. Les filtres stricts sont appliqués une seule fois et signalés dans `meta` ; ils ne sont jamais assouplis en
   silence. Quand l'explorateur simple élargit une recherche vide, il l'affiche.

Les notes sont converties entre systèmes : `grade_scale` accepte `"20"`, `"10"`, `"100"`, `"30"` et `"de"`
(échelle allemande de 1 à 5).

## Tuteur IA

`POST /api/tutor/advice` envoie la question de l'élève à OpenRouter (si `OPENROUTER_API_KEY` est définie) ou à
Gemini (si `GEMINI_API_KEY` est définie) et renvoie un conseil, un métier suggéré, une fourchette de salaire, des
employeurs et les critères à pondérer.

| Situation | Réponse |
|-----------|---------|
| Aucune clé, ou visiteur non connecté | `status: "stub"` : conseil type, aucun appel externe, la page dit pourquoi |
| Connecté et clé définie | `status: "ai"` avec `answer`, `career_salary_insight`, `recommended_criteria_codes` |
| Fournisseur indisponible, délai dépassé, réponse inutilisable | repli sur le conseil type (la cause est journalisée) |
| Question vide ou de plus de 2 000 caractères | `400` |
| Plus de 6 questions par minute ou 100 par jour pour un compte | `429` |

Seuls la question, le métier visé (facultatif), la langue de réponse et le code pays de l'élève quittent le
serveur, jamais le nom ni l'email. Le JSON du modèle est vérifié champ par champ (fourchette de salaire, au plus
3 employeurs, codes de critères existant dans `criteria_definitions`) avant d'atteindre la page.

## Espace école, messagerie et mise en avant

- **Candidatures** : `POST /api/applications` exige le consentement explicite de l'élève à partager son nom, son
  pays, sa moyenne, son budget et ses souhaits d'études (`share_profile: true`) ; un retrait reprend ce profil.
  La fiche université n'affiche plus de bouton de candidature : elle renvoie vers le site de l'école ou
  Parcoursup, et UniSup n'envoie rien à la place de l'élève. Les candidatures viennent donc de l'API ou du script
  de démonstration.
- **`/school`** : candidat·es de l'université, avec filtres par statut, recherche par nom et fiche profil
  (moyenne, budget, souhaits, critères pondérés, adéquation au programme calculée par le moteur). L'école peut
  accepter, refuser ou rouvrir une candidature. Les emails ne sont jamais partagés.
- **`/messages`** : une conversation par couple (élève, université), partagée par tous les comptes école de
  l'université, rafraîchie toutes les 8 secondes, avec compteur de non-lus dans l'en-tête. Un·e élève peut
  écrire à toute université qui a un compte école ; une école ne peut écrire qu'aux élèves qui ont candidaté (et
  partagent encore leur profil) ou qui ont écrit en premier. 2 000 caractères par message, 20 messages par
  minute et par expéditeur.
- Les conversations et candidat·es d'une autre université répondent 404 : les identifiants ne peuvent pas être
  sondés.
- **Mise en avant** (`project/server/sponsor_service.py`) : une école peut payer pour apparaître dans au plus
  2 emplacements « Sponsorisé » au-dessus des résultats (30 jours à 490 € HT, 90 jours à 1 290 € HT). Ces
  emplacements sont toujours signalés, ne modifient jamais le classement, et n'apparaissent que si l'école passe
  les filtres de l'élève (pays, distance, domaine, budget). **Le paiement est simulé** : la référence commence par
  `SIMULATED-` et aucune donnée bancaire n'est collectée.

## API

Toutes les routes répondent en JSON. L'authentification se fait par `Authorization: Bearer <token>` (le token est
renvoyé par `/api/auth/register` et `/api/auth/login`). La langue des messages suit `?lang=`, sinon la
langue du profil, sinon `Accept-Language`.

| Route | Accès | Rôle |
|-------|-------|------|
| `GET /api/health` | public | État du serveur et du moteur C |
| `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout` | public / connecté | Comptes et sessions |
| `GET` / `PUT` / `DELETE /api/auth/me`, `PUT /api/auth/password` | connecté | Profil, changement de mot de passe (déconnecte les autres sessions), suppression du compte |
| `GET /api/categories`, `GET /api/criteria` | public | Catégories d'établissements et 71 critères en 8 groupes |
| `GET` / `PUT /api/preferences` | connecté | Réponses au questionnaire et pondérations |
| `GET /api/countries` | public | Pays pris en charge (localisés) et nombre d'établissements |
| `GET /api/places?q=&country=` | public | Autocomplétion des villes de toute l'Europe, exonymes compris (« Cologne », « Wien ») |
| `GET /api/universities?q=&country_code=&limit=&offset=` | public | Annuaire paginé, insensible aux accents (`total_count`) |
| `GET /api/universities/{id}` | public | Fiche d'un établissement |
| `POST /api/search` | public | Moteur de suggestion (voir ci-dessous) |
| `GET /api/eu/institutions` | public | Annuaire européen paginé (onglet *Toute l'Europe*) |
| `GET /api/gov/parcoursup`, `.../status`, `.../cartography`, `.../apprenticeships`, `.../specialties` | public | Open data Parcoursup |
| `GET` / `POST /api/wishlist`, `DELETE /api/wishlist/{id}`, `POST /api/wishlist/merge` | connecté | Liste de souhaits (la fusion reprend la liste locale d'avant la connexion) |
| `POST /api/tutor/advice` | public (IA réelle si connecté) | Tuteur IA |
| `POST /api/sponsored`, `POST /api/sponsored/click` | public | Emplacements sponsorisés et comptage des clics |
| `POST /api/applications`, `GET /api/applications/mine`, `POST /api/applications/{id}/withdraw` | élève | Candidatures |
| `GET /api/school/overview`, `GET /api/school/students`, `GET` / `PUT /api/school/students/{application_id}` | école | Espace école |
| `GET` / `POST /api/school/sponsorship`, `POST /api/school/sponsorship/cancel` | école | Mise en avant |
| `GET /api/messages/threads`, `GET /api/messages/threads/{id}`, `POST /api/messages`, `POST /api/messages/threads/{id}/messages`, `GET /api/messages/unread` | élève, école | Messagerie |
| `POST /api/universities`, `DELETE /api/universities/{id}`, `POST /api/criteria` | admin | Gestion de l'annuaire et des critères |
| `GET /api/admin/stats`, `GET /api/admin/users`, `PATCH /api/admin/users/{id}` | admin | Statistiques, utilisateurs et rôles |
| `POST /api/gov/parcoursup/sync` | admin | Synchronisation Parcoursup dans la base |
| `GET` / `POST /api/admin/schools` | admin | Comptes école |

`POST /api/search` accepte, en plus des préférences sur les critères : `home_country`, `home_city` (ou
`home_lat` / `home_lon`), `country_codes` (noms, ISO2 ou ISO3), `target_cities`, `max_distance_km`,
`distance_importance` (0 à 5), `fields` (`cs_ai`, `engineering`, `business`, `health`, `law`, `arts`,
`humanities`, `sciences`), `fields_importance`, `diplomas`, `student_grade` + `grade_scale`, `max_budget_eur`,
`is_public`. La réponse contient `results`, `total_matched` et `meta` (notamment `home`, `notes`,
`considered`, `after_filters`, `excluded_by_distance`).

Exemple :

```bash
curl -s localhost:8000/api/search -H 'Content-Type: application/json' \
  -d '{"home_city": "Lyon", "max_distance_km": 50, "fields": ["cs_ai"], "student_grade": 14, "grade_scale": "20"}'
```

## Affichage mobile

`project/client/css/mobile.css` (chargé après `theme.css`) et `project/client/js/mobile.js` rendent chaque page
utilisable sur téléphone :

- sous 768 px, les tableaux de résultats deviennent une carte par ligne ; `mobile.js` recopie le titre de chaque
  colonne sur ses cellules (`data-label`) ;
- les zones tactiles font au moins 44 px et les champs 16 px, pour que Safari iOS ne zoome pas au focus ;
- l'en-tête garde le logo, l'appel à l'action et le menu sur une ligne (langue et connexion sont dans le menu) ;
- la fiche université s'ouvre en panneau depuis le bas ; dans l'explorateur, lancer une recherche ou changer
  d'onglet fait défiler jusqu'aux résultats ;
- les mises en page ordinateur et tablette ne changent pas, et le zoom au pincement reste actif.

## Arborescence

```
project/
├── server/            serveur HTTP, services métier, i18n, import des données
├── c_engine/          moteur de recherche en C11, Makefile et tests unitaires
├── client/            application monopage (HTML, CSS, JavaScript)
├── data/              jeux de données compressés et NOTICE.md (licences)
├── tools/             reconstruction des jeux de données
├── tests/             tests pytest (dont tests/security)
└── requirements.txt
docs/
├── user-guide.md      guide utilisateur
└── images/            captures d'écran du guide
```

Fichiers générés et ignorés par git : `project/build/` (bibliothèque C, binaire de test, cache des
téléchargements) et `project/data/*.db`.

## Licences des données

| Source | Licence |
|--------|---------|
| OpenAlex et Wikidata | CC0 |
| ETER (European Tertiary Education Register) | CC BY 4.0, attribution affichée dans le pied de page |
| GeoNames | CC BY 4.0, attribution affichée dans le pied de page |
| Open data Parcoursup | Licence Ouverte 2.0 |
| Fond de carte | © OpenStreetMap |

Le détail est dans [`project/data/NOTICE.md`](project/data/NOTICE.md).
