# Fine-tuning du reranker de démonstration

Le 27 décembre 2026, un seul entraînement de démonstration a été effectué avec
les paramètres fixés avant son lancement. Le modèle adapté corrige l'unique
inversion du préentraîné sur la validation, mais **ne dépasse pas BGE-M3**.
Sur le test final, les trois méthodes sont à égalité. Le classement actuel
reste donc BGE-M3 seul (`MAINTIDOC_STORAGE=qdrant`, `MAINTIDOC_RERANKER=none`).
Aucun ajustement du modèle ou des hyperparamètres n'a suivi l'ouverture du test.

## Données et séparation

| Ensemble | Manuel | Questions | Paires question/passage | Usage |
| --- | --- | ---: | ---: | --- |
| Train | Goulds e-HM, IM254R01 | 12 | 25 | Gradients uniquement sur cet ensemble |
| Validation | California Air Tools 2010A | 8 | 16 | Suivi avant/après l'époque et comparaison |
| Test | Goulds VIC, IOMGWVICR01-EN | 8 | 16 | Évaluation finale après gel |

Les chemins par défaut de `entrainer_reranker.py` sont explicitement
`resultats/datasets/reranker-v1/train.jsonl` et
`resultats/datasets/reranker-v1/validation.jsonl`. Le test n'est pas chargé
par l'entraînement. Les exemples vérifiés, les empreintes des textes et du
manifeste ainsi que l'appartenance des documents aux ensembles sont contrôlés.
Les questions, noms de document, groupes de manuel, empreintes des PDF et
empreintes des passages ne se recoupent pas entre ensembles.

Le lot complet ne contient que **28 questions**. L'entraînement final exige
toujours **au moins 800 questions vérifiées avec reviewer**, comptées dans
train + validation, sans utiliser les questions de test pour atteindre le seuil.
Ici, seuls 20 exemples sont disponibles pour ces deux ensembles : `--demo`
est donc obligatoire. Ce mode ne contourne pas les contrôles de vérification
ni de séparation. Les annotations proviennent d'une revue par agent des pages
sources ; aucune validation humaine experte n'est revendiquée.

SHA-256 des fichiers utilisés :

| Fichier | Empreinte |
| --- | --- |
| `train.jsonl` | `b15103d6121d79846bccb4b86b9650126dab4c5ba099eea846a390e358702723` |
| `validation.jsonl` | `3be1b5a18c1f281477b1102cd41946847939927543d6321b28fbba8e8824214c` |
| `test.jsonl` | `d9756b745813a504946a0948963360f950fbd456fd28f512131989d110d8b4f1` |

## Modèles et paramètres fixés

- Modèle de départ, identique à celui de l'évaluation précédente :
  `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, révision
  `1427fd652930e4ba29e8149678df786c240d8825`.
- 1 époque complète, lots de 2, soit **13 mises à jour sur 25 paires**.
  AdamW, taux d'apprentissage `2e-5`, décroissance des poids `0.01`,
  `BCEWithLogitsLoss`, norme maximale des gradients `1.0`, sans scheduler.
- CPU, `torch.float32`, 4 threads, graines Python et PyTorch 42,
  algorithmes déterministes activés pendant l'entraînement.
- Longueur maximale : 512 tokens ; maximum observé à l'entraînement : 292,
  aucun passage tronqué. Les figures sont représentées par leurs annotations
  textuelles vérifiées, sans entrée image dans le cross-encoder.
- Validation avant l'époque et après chaque époque. Sauvegarde du dernier
  état prévu, sans sélection du meilleur checkpoint, sans arrêt anticipé
  ni recherche d'hyperparamètres. Moyenne des pertes par lot : **1,056383** ;
  cette perte n'est pas une mesure de généralisation.
- Inférence des deux rerankers : CPU, lots de 4, 512 tokens, graine 42,
  4 threads. Maximum observé : 182 tokens sur validation et 288 sur test,
  sans troncature pour les deux modèles.
- Versions : `sentence-transformers` 6.3.0, `transformers` 5.27.1,
  `torch` 2.15.0, `ollama` 0.6.5.

Le modèle est sauvegardé localement dans `models/reranker-maintidoc-v1-demo/`.
Son fichier `maintidoc-training.json` conserve les paramètres, versions,
empreintes des données et des fichiers sauvegardés, et les classements de
validation avant/après entraînement. Empreinte des poids `model.safetensors` :
`148f62ed4eaa2391eb199101915c34b2662ac5049e77f146927225a84c1398a2`.
Un dossier de modèle existant ne peut pas être écrasé par le script.

La baseline utilise Ollama `bge-m3:latest`, 1 024 dimensions, sans préfixes,
avec similarité cosinus. Empreinte installée :
`7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab`.
Le mode PGVector conserve Nomic et ses préfixes ; il n'a pas été mesuré ici.

## Comparaisons sur les mêmes candidats

Pour chaque question, les trois méthodes classent tous les mêmes candidats
annotés et leurs textes exacts. Le reranker adapté n'a aucun candidat
supplémentaire, aucun texte corrigé et aucune étiquette modifiée après mesure.
Les égalités de score sont départagées par identifiant, sans regarder les labels.
Les métriques sont des moyennes par question : inverse du premier rang pertinent
à 10, nDCG à 10 avec gains `2^relevance - 1`, et rappel des pertinents à 3.

### Validation : 8 questions, CAT 2010A

| Méthode | MRR@10 | nDCG@10 | Recall@3 | Pertinent au rang 1 |
| --- | ---: | ---: | ---: | ---: |
| BGE-M3 seul | 1,000000 | 1,000000 | 1,000000 | 8/8 |
| Reranker préentraîné | 0,937500 | 0,953866 | 1,000000 | 7/8 |
| Reranker adapté, dernière époque fixée | 1,000000 | 1,000000 | 1,000000 | 8/8 |

Le suivi à l'époque 0 reproduit les résultats du préentraîné. À l'époque 1,
`c06` classe désormais `c-humming` devant `c-slow`, conformément à son
annotation. Le modèle adapté rejoint la baseline sur cette question.

### Gel puis test final : 8 questions, Goulds VIC

Après la comparaison de validation, le protocole a été figé le
**27 décembre 2026 à 02:17:17 UTC** dans
`resultats/protocole-reranker-v1-demo.json`. Il conserve les empreintes des
fichiers du modèle et du manifeste d'entraînement, les hyperparamètres,
les paramètres d'inférence, le modèle BGE-M3 et les empreintes des trois
ensembles reprises du manifeste, sans lire les exemples de test à ce stade.

La première lecture du test intervient ensuite pour vérifier son empreinte,
puis calculer la baseline. Le rapport final est horodaté **02:18:09 UTC**.
Le comparateur exige `--split test`, les chemins explicites et le protocole ;
il refuse un modèle, des paramètres ou des données modifiés depuis le gel.

| Méthode | MRR@10 | nDCG@10 | Recall@3 | Pertinent au rang 1 |
| --- | ---: | ---: | ---: | ---: |
| BGE-M3 seul | 1,000000 | 1,000000 | 1,000000 | 8/8 |
| Reranker préentraîné | 1,000000 | 1,000000 | 1,000000 | 8/8 |
| Reranker adapté figé | 1,000000 | 1,000000 | 1,000000 | 8/8 |

Les empreintes ont été revérifiées après le test : poids et paramètres sont
inchangés. Aucun second entraînement n'a été lancé en fonction de ces scores.

## Limites et décision

Les scores portent sur des groupes annotés fixes, **pas sur une recherche dans
tout le corpus**. Validation et test n'ont chacun que huit questions sur un seul
manuel, avec exactement un positif et un négatif par question. Recall@3 est
nécessairement égal à 1 ; MRR@10 et nDCG@10 distinguent seulement les rangs 1 et 2.
L'égalité parfaite sur le test traduit un plafond de ce petit protocole et
ne prouve ni une performance parfaite en production, ni un gain généralisable.

Le train ne contient que douze questions et vingt-cinq paires, loin du seuil
final. Les sujets couvrent trois manuels distincts mais pas la diversité du
parc, les questions sans réponse ou les grands ensembles de négatifs difficiles.
Cette démonstration valide le fonctionnement technique de l'adaptation.
**Elle ne justifie pas d'activer le modèle adapté dans l'application.**
La configuration et le classement applicatifs restent inchangés. Une future
expérience devra utiliser davantage de documents et de candidats ; ce test
étant désormais consulté, il ne doit pas guider de futurs ajustements.

## Exécution, artefacts et tests

Commandes de l'essai réalisé, avec les modèles déjà en cache local :

```bash
HF_HUB_OFFLINE=1 uv run --no-sync --env-file .env python entrainer_reranker.py --demo
HF_HUB_OFFLINE=1 uv run --no-sync --env-file .env python evaluer_reranker.py \
  --adapted models/reranker-maintidoc-v1-demo \
  --output resultats/evaluation-reranker-adapte-validation.json \
  --freeze-protocol resultats/protocole-reranker-v1-demo.json
```

Le rapport BGE-M3 de validation de l'étape précédente a été réutilisé après
contrôle du dataset, des candidats, des paramètres et de l'empreinte Ollama.
Après gel, `verifier_protocole` a été exécuté avant le calcul de la baseline
de test via `evaluer_baseline.evaluer(..., split='test')`, puis :

```bash
HF_HUB_OFFLINE=1 uv run --no-sync --env-file .env python evaluer_reranker.py \
  --split test --dataset resultats/datasets/reranker-v1/test.jsonl \
  --baseline resultats/evaluation-baseline-test.json \
  --adapted models/reranker-maintidoc-v1-demo \
  --protocol resultats/protocole-reranker-v1-demo.json \
  --output resultats/evaluation-reranker-final-test.json
```

Les commandes décrivent cette exécution : le dossier du modèle et le protocole
existants sont protégés contre l'écrasement. Les artefacts détaillés restent
locaux, dans les dossiers déjà ignorés par Git :

- `models/reranker-maintidoc-v1-demo/` : poids, tokenizer et manifeste ;
- `resultats/evaluation-reranker-adapte-validation.json` : trois classements ;
- `resultats/protocole-reranker-v1-demo.json` : gel avant test ;
- `resultats/evaluation-baseline-test.json` et
  `resultats/evaluation-reranker-final-test.json` : résultats du test ;
- `resultats/controle-fine-tuning-v1.json` : contrôles indépendants des métriques,
  de l'identité des textes candidats, des séparations et des empreintes.

Les métriques ont été recalculées indépendamment depuis les scores et les rangs.
Les tests synthétiques suivis dans `tests/test_fine_tuning_reranker.py` couvrent
le seuil de 800, le mode démo, les fuites, le suivi de validation, la sauvegarde,
les empreintes, le gel sans lecture du test, les modifications après gel et les
trois classements sur un même groupe de candidats. Aucun extrait de manuel
n'est nécessaire à ces tests. Les anciens tests d'évaluation locaux restent
également exécutables sous `resultats/tests/test_evaluation_local.py`.

Vérification exécutée :

```bash
.venv/bin/python -m pytest -q tests resultats/tests/test_evaluation_local.py
```

**311 tests réussis** : 277 dans `tests/`, dont 26 nouveaux cas synthétiques,
et 34 cas locaux d'évaluation. Les 9 avertissements concernent les dépendances
PDF et les index du Qdrant local.

Les PDF, extraits du dataset, poids et résultats détaillés ne sont pas ajoutés
au dépôt public. Le commit porte sur les scripts, les tests synthétiques et
cette documentation.
