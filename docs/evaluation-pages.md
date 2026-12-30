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

## Comparaison après ajout du vocabulaire technique bilingue

Le calcul compare les mêmes extraits et les mêmes questions avec et sans
enrichissement. La recherche ajoute des équivalents anglais des termes français.
Dans les 20 meilleurs passages, elle privilégie ceux qui contiennent au moins
deux mots de ces équivalents, hors sommaires. Le tri conserve l’ordre vectoriel
au sein de chaque groupe. Les distances restent celles de la recherche vectorielle.

| Lot | Rang 1 avant | Rang 1 après | Trois premiers avant | Trois premiers après |
|---|---:|---:|---:|---:|
| Goulds | 7/12 | 10/12 | 10/12 | 12/12 |
| California Air Tools | 5/8 | 7/8 | 7/8 | 8/8 |
| Total | 12/20 | 17/20 | 17/20 | 20/20 |

Les questions e04, e10 et c08 passent respectivement des rangs 6, 4 et 4 au
premier rang. Les questions e09 et c02 passent du deuxième au premier rang.
Aucun recul de rang sur ces 20 questions. Le lot de validation a servi à choisir
le vocabulaire. Les résultats décrivent donc un réglage sur le pilote et ne
mesurent pas la généralisation à de nouveaux manuels.

Les champs JSON `rang_avant`, `top1_avant` et `top3_avant` permettent de
comparer la référence aux champs `rang`, `top1` et `top3`. Les six tests ciblés
ont réussi dans Docker. Sur l’index Qdrant du manuel Goulds, la recherche
multimodale a classé en tête les pages 3, 4, 7 et 7 pour e01, e04, e09 et e10.
Le second manuel a été mesuré hors index, sans import dans le compte de démonstration.
