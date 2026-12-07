# Dossier de présentation — Secteur public (MESR / beta.gouv.fr / DINUM / Onisep)

## 1. Positionnement recommandé : brique complémentaire, pas remplacement frontal

Proposer de « remplacer Parcoursup » se heurte aux contraintes de commande publique, d’homologation RGS/SecNumCloud et de cadre légal de l’affectation nationale.
L’angle le plus crédible et directement activable pour UniSup est de le présenter comme **une brique open-source complémentaire d’aide à l’orientation et de mobilité européenne** :

1. **En amont des vœux** : aider les lycéens et leurs familles à explorer les formations (France + Europe) selon des critères compréhensibles, transparents et pondérés par l’élève.
2. **Transparence des données** : montrer explicitement ce qui est connu vs non publié (`coverage`, `has_admission_data`, `sector_known`, `tuition_is_estimate`) plutôt que de masquer l’incertitude.
3. **Dimension européenne** : répondre à un angle mort fréquent de l’orientation nationale en intégrant ~3 200 établissements de l’UE/AELE/Royaume-Uni (OpenAlex + registre officiel européen ETER) avec les formations Parcoursup.

---

## 2. Ce que UniSup démontre déjà techniquement

- **100 % Open Data et sourcé** :
  - Parcoursup Open Data (`data.enseignementsup-recherche.gouv.fr`, Licence Ouverte 2.0).
  - ETER (European Tertiary Education Register, CC BY 4.0), OpenAlex & Wikidata (CC0 1.0), GeoNames (CC BY 4.0).
- **Moteur déterministe et auditable** :
  - Scoring multicritère écrit en C11 (`project/c_engine/search_engine.c`) avec tests unitaires dédiés.
  - Aucune « boîte noire » sur le classement : les critères, pondérations, couverture de données et probabilités indicatives sont explicites.
- **Sobriété et portabilité** :
  - Backend Python standard + SQLite, frontend Vanilla JS, une seule dépendance Python (`requests`), conteneurisable (`Dockerfile` à la racine).
  - Support natif des **24 langues officielles de l’UE** et mise en page mobile dédiée.
- **Minimisation des données & consentement** :
  - Exploration sans compte.
  - Partage de profil soumis à un consentement explicite (`share_profile: true`), révocable à tout moment, sans exposition de l’adresse e-mail aux établissements.

---

## 3. Interlocuteurs pertinents à contacter

1. **Incubateur beta.gouv.fr (DINUM) / Incubateur du MESR** :
   - Présenter le prototype comme une expérimentation d’amélioration de l’orientation pré-Parcoursup et de la mobilité étudiante européenne.
2. **Communauté BlueHats (DINUM)** :
   - Partager le dépôt open source (licence MIT) auprès des agents publics travaillant sur le logiciel libre et les données ouvertes de l’enseignement supérieur.
3. **Onisep / Équipes Open Data du MESR** :
   - Montrer un cas d’usage concret de réutilisation des jeux de données Parcoursup + ETER.
4. **Dispositifs étudiants / GovTech** :
   - Statut étudiant-entrepreneur **Pépite** (si l’équipe est étudiante) ou programmes d’innovation publique / achat public innovant si le projet évolue vers un service opéré.

---

## 4. Checklist avant envoi

- [ ] Déployer une **démo publique en ligne** (ex. via le `Dockerfile` fourni sur un hébergeur européen).
- [ ] Enregistrer une **vidéo de démo de 90 secondes** montrant : recherche multi-critères, transparence du score, fiche formation Parcoursup / UE, vue mobile.
- [ ] Rédiger un **message court (10 lignes max)** centré sur le problème résolu pour les lycéens, avec lien vers la démo, le dépôt GitHub et la vidéo.
