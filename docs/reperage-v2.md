# Évaluation du reranker de repérage v2

Le 31 décembre 2026, MaintiDoc a comparé trois classements sur les mêmes
deux passages par question, un pertinent et un distracteur. Le modèle adapté
a suivi une époque de 161 mises à jour, avec des lots de huit paires.
Le protocole a été figé après validation et avant le calcul des scores de test.

| Méthode | Premier rang sur validation | Premier rang sur VIC | MRR@10 sur VIC | NDCG@10 sur VIC |
|---|---:|---:|---:|---:|
| BGE-M3 | 126/160 | 8/8 | 1,0000 | 1,0000 |
| CrossEncoder initial | 119/160 | 8/8 | 1,0000 | 1,0000 |
| CrossEncoder adapté | 153/160 | 7/8 | 0,9375 | 0,9539 |

L’erreur du modèle adapté concerne la question v03 sur le rinçage du réservoir
de palier. Avec deux candidats, le rappel à trois vaut automatiquement 100 %.
Le test mesure le classement de passages présélectionnés. Pour une recherche
sur toutes les pages, consulter [l’évaluation des pages](evaluation-pages.md).

## Composition des lots

Le lot local contient 640 questions d’entraînement et 160 de validation.
Sur ces 800 questions, 30 ont fait l’objet d’une revue par agent et 770
vérifient automatiquement la présence conjointe de deux termes dans un bloc.
Les huit questions VIC du pilote sont réservées au test de cette version.
Ce manuel a déjà servi à des évaluations antérieures.

Sur les 148 recherches de termes en validation, le modèle passe de 110 à
144 premiers rangs corrects. Sur les 12 questions techniques, il reste à
9/12, contre 11/12 pour BGE-M3. Le mode par défaut conserve le classement
existant. L’usage général du modèle adapté demanderait une évaluation
sur davantage de questions métier revues par des techniciens.

## Essai local

Le script `python -m scripts.preparer_reperage` utilise les PDF locaux du
catalogue et les dossiers privés `reranker-v1` et `extension-documentaire-01`
sous `resultats/datasets`. Il crée `reranker-reperage-v2` une seule fois.
Les poids, extraits et rapports détaillés restent locaux.

Pour tester le modèle déjà entraîné dans le conteneur API équipé de
sentence-transformers, exécuter depuis la racine du projet avec le manuel
e-HM déjà indexé.

```sh
docker compose --profile integrated exec -T \
  -e MAINTIDOC_RERANKER=adapted \
  -e MAINTIDOC_RERANKER_PATH=models/reranker-reperage-v2 \
  api python -c 'from recherche_multimodale import rechercher
from reranker import charger
r = rechercher("Quelles colonnes contient le tableau de la page 7 ?", "manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf")
print([(x[1], x[2]) for x in r], charger.cache_info())'
```

Pour une activation persistante, définir `MAINTIDOC_RERANKER=adapted` et
`MAINTIDOC_RERANKER_PATH=models/reranker-reperage-v2` dans le fichier local
`.env` avant le prochain déploiement de l’API. La valeur `none` désactive le
reclassement. Le conteneur utilise le dossier local `models` en lecture seule.
