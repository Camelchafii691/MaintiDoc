# Catalogue documentaire de maintenance

30 manuels récupérés pour examen local. Les empreintes identifient les versions exactes.

Les droits d’utilisation et de redistribution restent à confirmer. Aucun nouvel accès applicatif ni aucune indexation ne sont accordés par ce script.

| Famille | Fabricant / modèles | Version | Pages | Texte | Images ou tracés | Tableaux détectés |
| --- | --- | --- | ---: | --- | --- | --- |
| pompes | Xylem / Goulds Water Technology — 3657, 3757 | IM009R03 | 24 | oui | oui | 5 pages |
| pompes | Xylem / Goulds Water Technology — 3656, 3756 | IM010R011 | 48 | oui | oui | 17 pages |
| pompes | Xylem / Goulds Water Technology — ICS, ICS-F | IM011 Rev 8 — 2025-10 | 32 | oui | oui | 16 pages |
| pompes | Xylem / Goulds Water Technology — SHV, NPV | IM101R05 | 36 | oui | oui | 11 pages |
| pompes | Xylem / Goulds Water Technology — VIC | IOMGWVICR01 — en | 32 | oui | oui | 11 pages |
| pompes | Xylem / Goulds Water Technology — HSC | IM008R04 — 2015-10 | 24 | oui | oui | 6 pages |
| pompes | Xylem / Goulds Water Technology — NPO | IM012R06 — 2015-07 | 24 | oui | oui | 6 pages |
| pompes | Xylem / Goulds Water Technology — NPE | IM013 Rev 13 — 2025-10 | 24 | oui | oui | 9 pages |
| pompes | Xylem / Goulds Water Technology — MCC | IM060 Rev 6 — 2025-07 | 16 | oui | oui | 9 pages |
| pompes | Xylem / Goulds Water Technology — e-SV | IM228 Rev 11 — 2026-05 | 56 | oui | oui | 29 pages |
| pompes | Xylem / Goulds Water Technology — BF03S | IM129R02 — 2015-09 | 32 | oui | oui | 9 pages |
| pompes | Xylem / Goulds Water Technology — Single Phase Sump, Effluent and Sewage | IM127R07 — 2019-03 | 40 | oui | oui | 12 pages |
| pompes | Xylem / Goulds Water Technology — 1310 | 90002801_3.0 — 2019-12 | 24 | oui | oui | 11 pages |
| pompes | Xylem / Goulds Water Technology — J5, J7, J10, J15, J5S, J7S, J10S, J15S, HSJ, SJ | IM102R13 — 2025-06 | 36 | oui | oui | 11 pages |
| pompes | Xylem / Goulds Water Technology — 5 inch and larger submersible pumps | IM103 Rev 3 — 2012-07 | 48 | oui | oui | 26 pages |
| compresseurs | California Air Tools — 2010A | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4610AC | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4620AC | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 2 pages |
| compresseurs | California Air Tools — 8010 | 2022-12 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 10020C | 2016-06 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 1P1060S | 2016-09 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 2010SP | 2022-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4610S | 2024-08 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 4710SQ | 2023-11 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 5020W | 2024-07 — libellé de la bibliothèque fabricant | 16 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 8010A | 2019-03 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 10020AC | 2019-03 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 15020C | 2022-03 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 20020 | 2020-01 — libellé de la bibliothèque fabricant | 17 | oui | oui | 1 pages |
| compresseurs | California Air Tools — 20040C | 2022-12 — libellé de la bibliothèque fabricant | 15 | oui | oui | 2 pages |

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
