# Évaluation du reranker préentraîné

Évaluation exécutée le 27 décembre 2026, sans fine-tuning. Sur les **8 questions
de validation**, BGE-M3 place le passage pertinent en première position 8 fois,
contre 7 pour le reranker préentraîné. Cette expérience ne justifie donc pas
de remplacer le classement par embeddings dans cette configuration.

| Méthode | MRR@10 | nDCG@10 | Recall@3 |
| --- | ---: | ---: | ---: |
| Embeddings BGE-M3, similarité cosinus | 1,000000 | 1,000000 | 1,000000 |
| Reranker préentraîné, sans fine-tuning | 0,937500 | 0,953866 | 1,000000 |

## Données et protocole

Le fichier évalué est `resultats/datasets/reranker-v1/validation.jsonl`,
SHA-256 `3be1b5a18c1f281477b1102cd41946847939927543d6321b28fbba8e8824214c`.
Il contient 8 questions en français sur le manuel anglais
`california-air-tools-2010a-2024-08.pdf`, soit 16 couples question/passage
et 13 textes de passages distincts. Chaque question possède exactement deux
candidats annotés : un pertinent et un négatif proche du sujet.

Les deux méthodes classent **les mêmes textes et les mêmes candidats**.
La baseline encode les questions et les passages avec le modèle configuré,
puis calcule la similarité cosinus. Le reranker reçoit tous les candidats
classés par la baseline, sans ajout ni suppression. Les égalités de score
sont départagées par identifiant de candidat, indépendamment des étiquettes.
Les empreintes des textes, les candidats et les métriques du rapport baseline
sont contrôlés avant la comparaison.

Il s'agit d'un classement dans des groupes de candidats annotés fixes,
pas d'une recherche dans tout le corpus ni d'une validation de la génération
des réponses. `test.jsonl` n'a pas été lu et reste réservé à la comparaison
finale. Le script refuse ce fichier et les exemples hors validation.
Le manifeste permet aussi de contrôler l'appartenance des documents au split.
Les pages et annotations ont été vérifiées lors de la préparation par un agent ;
elles n'ont pas reçu de validation humaine experte.

## Modèles et paramètres

- Mode exécuté : `MAINTIDOC_STORAGE=qdrant` ; embeddings Ollama `bge-m3:latest`,
  1 024 dimensions, sans préfixe de question ou de passage.
  Empreinte du modèle installé :
  `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`.
- Le mode `pgvector` conserve `nomic-embed-text`, 768 dimensions, avec les
  préfixes `search_query: ` et `search_document: `. Cette sélection est couverte
  par les tests ; aucun résultat réel Nomic n'est présenté dans ce rapport.
- Reranker : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, révision figée
  `1427fd652930e4ba29e8149678df786c240d8825`, chargé depuis le cache local.
  Aucun modèle adapté, entraînement ou ajustement sur les résultats de validation.
- Inférence CPU, `torch.float32`, 4 threads, lots de 4, graine 42,
  longueur maximale de 512 tokens. Sur les 16 couples, le maximum observé
  est de 182 tokens : aucun couple n'a été tronqué.
- Versions : `sentence-transformers` 6.3.0, `transformers` 5.27.1,
  `torch` 2.15.0, `ollama` 0.6.5.

Les métriques sont moyennées par question : MRR@10 utilise l'inverse du rang
du premier pertinent ; nDCG@10 utilise les gains `2^relevance - 1` avec
décroissance logarithmique ; Recall@3 divise le nombre de pertinents parmi
les trois premiers par le nombre de pertinents du groupe annoté.

## Erreur observée et limites

Sur `c06`, qui demande la cause et l'action pour un moteur qui ne démarre pas
et bourdonne, BGE-M3 classe `c-humming` devant `c-slow`. Le reranker inverse
ces deux passages et privilégie ainsi le démarrage lent. Pour cette question,
son MRR@10 est de 0,5 et son nDCG@10 de 0,630930. Les sept autres questions
gardent le passage pertinent au premier rang. Les étiquettes et les paramètres
n'ont pas été modifiés pour corriger ce résultat.

**Huit questions sur un seul manuel constituent un échantillon très limité.**
Avec seulement deux candidats par question, Recall@3 vaut nécessairement 1
et ne départage pas les méthodes. MRR@10 et nDCG@10 distinguent ici uniquement
les rangs 1 et 2. Ces scores ne mesurent ni le rappel sur le corpus complet,
ni la généralisation aux autres fabricants. Il faudra une évaluation finale
sur les documents de test et davantage de candidats pour conclure plus largement.

## Reproduction et contrôles

Depuis la racine du dépôt, avec les modèles déjà présents localement :

```bash
HF_HUB_OFFLINE=1 uv run --no-sync --env-file .env python evaluer_baseline.py
HF_HUB_OFFLINE=1 uv run --no-sync --env-file .env python evaluer_reranker.py
```

Le second script consomme le rapport du premier et vérifie que le dataset,
le mode de stockage et l'empreinte du modèle d'embeddings correspondent.
La comparaison concerne uniquement le modèle préentraîné ; l'ancienne option
`--adapted` ne fait pas partie de ce protocole.

Rapports détaillés conservés localement sous `resultats/`, exclu de Git :

- `evaluation-baseline-validation.json` : scores cosinus et rangs par question ;
- `evaluation-reranker-validation.json` : comparaison par question, métriques,
  empreintes, versions, paramètres, longueurs et durées mesurées.

Les métriques ont également été recalculées indépendamment à partir des rangs.
Les tests couvrent les métriques et leurs seuils, les égalités de score,
la sélection BGE-M3/Nomic, les données invalides, le refus du test, les rapports
baseline incohérents et l'identité des candidats transmis au reranker.
Les tests spécifiques à cette préparation restent locaux dans
`resultats/tests/test_evaluation_local.py` ; la commande de vérification est :

```bash
.venv/bin/python -m pytest -q tests resultats/tests/test_evaluation_local.py
```

Résultat : **285 tests réussis** (251 existants et 34 cas locaux d'évaluation).
Les 9 avertissements concernent les dépendances PDF et les index du Qdrant local.

Les PDF, les extraits du dataset et les résultats détaillés ne sont pas publiés.
