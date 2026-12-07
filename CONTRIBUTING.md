# Contribuer à UniSup

Les contributions (issues, améliorations d’accessibilité, traductions, données, correctifs) sont les bienvenues.

## Prérequis

- Python 3.10+
- `gcc` et `make` (pour le moteur de recherche en C11)

## Installation locale

```bash
pip install -r project/requirements.txt
cp .env.example .env   # optionnel
python3 -m project.server
```

## Lancer les tests avant toute Pull Request

```bash
make -C project/c_engine test
python3 -m unittest discover -s project/tests
python3 -m unittest discover -s project/tests/security
```

## Règles de contribution

- Ne jamais commiter de fichier `.env`, de clé API ou de base SQLite générée localement.
- Toute modification du moteur C ou de l’API doit être couverte par des tests.
- Respecter les licences des jeux de données décrites dans [`project/data/NOTICE.md`](project/data/NOTICE.md).
