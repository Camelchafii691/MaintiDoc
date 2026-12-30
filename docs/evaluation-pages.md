# Classement des pages sur deux manuels

Le 30 décembre 2026, BGE-M3 a placé la page annotée parmi les trois premières
pour 17 questions sur 20. Les deux lots sont présentés séparément car le manuel
Goulds sert aussi à l’entraînement du pilote.

| Manuel et lot | Pages PDF | Extraits | Première page proposée correcte | Page attendue dans les trois premières |
|---|---:|---:|---:|---:|
| Goulds e-HM, entraînement | 8 | 30 | 7/12 | 10/12 |
| California Air Tools 2010A, validation | 16 | 27 | 5/8 | 7/8 |

## Cas à examiner

| Question | Sujet | Page attendue | Rang | Trois premières pages |
|---|---|---:|---:|---|
| e04 | Auto-amorçage et construction de la pompe | 4 | 6 | 1, 7, 6 |
| e10 | Blocage de la roue par des solides | 7 | 4 | 6, 3, 5 |
| c08 | Liquides de nettoyage interdits | 12 | 4 | 1, 16, 8 |

## Méthode et limites

Le script vérifie les empreintes des PDF contre les annotations. Pour chaque
question, il compare son vecteur à tous les extraits de texte et de tableaux
du manuel correspondant. Chaque page garde son meilleur cosinus. Une page
absente compte comme un échec. Les annotations ont été revues par un agent,
sans validation experte.

Cette mesure isolée ne teste ni le classement des images, ni les règles de
routage de l’agent, ni la génération. Les trois questions sur des figures
sont évaluées sur le texte et les tableaux de la page. Une page bien classée
peut contenir plusieurs passages dont un seul est pertinent. Le lot de test
final reste réservé.

## Reproduction

Depuis la racine du dépôt, utiliser l’environnement Python de MaintiDoc avec
Ollama local, BGE-M3 et le mode Qdrant. Les PDF et les lots locaux décrits
dans [la préparation du pilote](dataset.md) doivent être présents. Le calcul
ne modifie aucune collection.

```sh
python -m scripts.evaluer_pages
python -m unittest discover -s tests -p test_evaluation_pages.py -v
```

Chaque ligne JSON de sortie donne les compteurs et les rangs par question.
