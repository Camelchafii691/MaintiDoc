# Catalogue du premier lot de maintenance

Dix manuels récupérés pour examen local. Les empreintes identifient les versions exactes.

Les droits d’utilisation et de redistribution restent à confirmer. Aucun nouvel accès applicatif ni aucune indexation ne sont accordés par ce script.

| Famille | Fabricant / modèles | Version | Pages | Texte | Images ou tracés | Tableaux détectés |
| --- | --- | --- | ---: | --- | --- | --- |
| pompes | Xylem / Goulds Water Technology — 3657, 3757 | IM009R03 | 24 | oui | oui | 5 pages |
| pompes | Xylem / Goulds Water Technology — 3656, 3756 | IM010R011 | 48 | oui | oui | 17 pages |
| pompes | Xylem / Goulds Water Technology — ICS, ICS-F | IM011 Rev 8 — 2025-10 | 32 | oui | oui | 16 pages |
| pompes | Xylem / Goulds Water Technology — SHV, NPV | IM101R05 | 36 | oui | oui | 11 pages |
| pompes | Xylem / Goulds Water Technology — VIC | IOMGWVICR01 — en | 32 | oui | oui | 11 pages |
| compresseurs | California Air Tools — 2010A | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4610AC | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4620AC | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 2 pages |
| compresseurs | California Air Tools — 8010 | 2022-12 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 10020C | 2016-06 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |

URL, empreintes, pages de contrôle et identifiants : [catalogue.json](catalogue.json).

Les PDF tiers restent locaux dans `documents/pompes/` et `documents/compresseurs/`.

Récupération sur un autre poste :

```sh
uv run python scripts/preparer_corpus.py --download
```

Vérification des fichiers sans téléchargement :

```sh
uv run python scripts/preparer_corpus.py --check
```

Une version distante différente exige une nouvelle validation. Les fichiers existants ne sont jamais écrasés.
