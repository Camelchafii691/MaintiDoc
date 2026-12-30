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

## Test séparé sur Goulds VIC

Le 30 décembre 2026, la recherche du commit `4ed8087` a classé 119 extraits
de texte et de tableaux provenant du PDF VIC de 32 pages. Sur huit questions,
la page attendue arrive **3 fois en tête (37,5 %)** et **5 fois parmi les trois
premières (62,5 %)**. Ces résultats sont identiques avec et sans enrichissement.
Aucune des huit requêtes n’a reçu de terme anglais supplémentaire.

| Question | Source attendue | Page PDF | Rang | Trois premières pages |
|---|---|---:|---:|---|
| v01 | Tableau | 28 | 1 | 28, 8, 7 |
| v02 | Tableau | 22 | 1 | 22, 21, 6 |
| v03 | Texte | 22 | 3 | 21, 6, 22 |
| v04 | Texte | 22 | 1 | 22, 6, 4 |
| v05 | Texte | 13 | 3 | 4, 23, 13 |
| v06 | Texte | 29 | 5 | 4, 6, 12 |
| v07 | Figure | 7 | 4 | 18, 1, 6 |
| v08 | Figure | 19 | 5 | 6, 18, 8 |

Les trois pages hors des trois premières concernent la commande de pièces de
rechange et les repères des figures 1 et 14. Le test n’utilise ni les pixels
des schémas ni le routage des demandes de section. Il ne permet donc pas de
déduire les réponses de l’application complète. Le score de 8/8 de
[l’évaluation du reranker](fine-tuning-reranker.md) portait sur des extraits
présélectionnés. Ici, tous les extraits du manuel sont en concurrence.

Le VIC a été tenu à l’écart du réglage bilingue. Les résultats sur ce seul
manuel ne suffisent pas à établir un gain généralisable. Conserver ces mesures
comme référence et utiliser d’autres documents pour les prochains réglages.

### Reproduction du test VIC

Avec les mêmes prérequis que pour les deux premiers manuels, lancer
`python -m scripts.evaluer_pages --test-final`. Cette option sélectionne
uniquement le PDF VIC et le lot de test. Le script vérifie leurs empreintes
avant de décoder les questions. Sans cette option, il reste limité aux deux
lots de développement. Les neuf tests ciblés ont réussi dans Docker.

## Vérification ciblée des références hors VIC

La recherche multimodale peut lancer une seconde requête sur le numéro de
figure ou sur la commande de pièces. Elle filtre les extraits sur le document
autorisé et le sujet initial, y compris après une reformulation. Un numéro de
figure peut apparaître dans une légende ou un renvoi. Sa présence ne prouve
pas le sens d’un repère graphique. Si les passages récupérés ne mentionnent pas
la figure demandée, cette recherche ne renvoie aucun extrait.

Essais sur les PDF locaux avec les vecteurs BGE-M3 classés en mémoire.

| Manuel | Demande | Pages PDF retrouvées |
|---|---|---|
| Goulds 3657/3757 | Figure 6 | 13, 21, 4, confirmées dans les trois versions linguistiques |
| Goulds 3657/3757 | Figure 60 | Aucun extrait |
| Goulds e-HM | Informations de commande des pièces | 7 |
| Goulds e-HM | Rubrique Spare parts | 3 |
| California Air Tools 2010A | Informations de commande des pièces | 3 |

Le manuel 3657/3757, sans affectation dans le catalogue, a servi au développement.
Il convient de l’écarter des futurs tests indépendants. Le lot VIC n’a pas été
réutilisé pour ajuster ce changement. Sur l’index Qdrant e-HM, les deux recherches
de pièces et la demande de figure 60 ont donné les mêmes résultats attendus.
Ces contrôles portent sur la sélection des extraits, sans évaluer la réponse générée.
Les 24 tests de `test_references.py`, `test_figures.py` et `test_evaluation_pages.py`
ont réussi dans Docker.
