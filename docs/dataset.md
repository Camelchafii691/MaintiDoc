# Dataset pilote pour le reranker

## État et portée

Préparation réalisée le **27 décembre 2026** : **28 questions techniques, 28 candidats pertinents et 29 candidats négatifs**, soit **57 paires question–passage**. Les fichiers sont générés et contrôlés localement. Les annotations ont fait l'objet d'une revue du texte et des pages rendues par l'agent ; **aucune validation humaine experte de maintenance n'est revendiquée**.

Il s'agit d'un lot pilote pour vérifier le pipeline et amorcer l'annotation. Le seuil existant de **800 questions vérifiées** dans `entrainer_reranker.py` reste inchangé : ce lot ne permet pas un entraînement final hors mode `--demo`. Aucun entraînement ni calcul de performance du reranker n'a été lancé pendant cette préparation.

## Existant examiné

- `preparer_dataset.py` produisait 12 questions train et 4 questions d'évaluation sur des pages entières du même manuel e-HM, avec `verified=false` et `reviewer=null`.
- `datasets/demo/train.jsonl` et `datasets/demo/evaluation.jsonl` restent inchangés. Ce corpus historique mélange le même document dans train et évaluation ; il ne sert pas à mesurer la généralisation entre manuels.
- `entrainer_reranker.py` lit des questions avec une liste `candidates`, puis transforme chaque candidat en paire `(query, text, relevance)` pour une perte binaire. Le nouveau format conserve cette interface.
- Le script d'entraînement contrôle les questions communes, mais pas les documents communs. La séparation stricte par document est donc contrôlée dans le nouveau préparateur avant écriture.
- `evaluer_reranker.py` utilise le même format de candidats, mais sa baseline est encore Nomic et son texte de portée décrit l'ancienne démonstration. Il faudra adapter et vérifier cette évaluation avant de publier des métriques de généralisation sur le nouveau lot.

L'ancien générateur reste accessible explicitement avec `python preparer_dataset.py --demo`. Sans cette option, le script prépare le lot local vérifié décrit ici.

## Manuels et séparation

| Ensemble | Manuel et version | Empreinte SHA256, préfixe | Questions | Paires | Positifs texte / tableaux / figures |
| --- | --- | --- | ---: | ---: | --- |
| Train | Goulds e-HM, IM254R01 | `518bcc3e0f1b` | 12 | 25 | 6 / 4 / 2 |
| Validation | California Air Tools 2010A, fichier catalogue 2024-08 | `6685b09ac0d4` | 8 | 16 | 5 / 2 / 1 |
| Test | Goulds VIC, IOMGWVICR01-EN | `480ae6a59faf` | 8 | 16 | 4 / 2 / 2 |
| **Total** | **3 manuels** | **3 versions distinctes** | **28** | **57** | **15 / 8 / 5** |

Les chemins et empreintes complètes sont fixés dans `DOCUMENTS` du script et dans le manifeste local. Chaque manuel contient du texte, des figures et des tableaux. Les candidats positifs comme négatifs appartiennent au manuel de leur ensemble. La validation et le test utilisent des manuels entièrement absents du train, et non des pages tirées du même manuel.

Les groupes de documents et les empreintes servent à détecter une réutilisation entre ensembles même sous un autre nom de fichier. Une future version ou traduction du même manuel doit conserver son groupe et rester dans un seul ensemble. Aucune répartition aléatoire par passage n'est effectuée.

Le manuel de test est consulté pour vérifier les annotations, mais n'a servi ni à un entraînement, ni au choix d'hyperparamètres, ni à une sélection de modèle pendant cette préparation.

## Droits et périmètre Git

L'utilisateur a explicitement confirmé dans cette conversation l'utilisation **locale uniquement** des trois manuels, le 27 décembre 2026, sans publication des PDF ni des extraits. Cette autorisation ciblée est consignée avec les empreintes dans le registre local `review.json`. Elle ne constitue pas une licence générale de redistribution et ne modifie pas les autorisations applicatives.

Les statuts du catalogue initial restent « à confirmer » pour le corpus général. L'autorisation reçue ici porte uniquement sur les trois manuels sélectionnés et sur cette préparation locale.

Le dépôt GitHub est public. Le droit de push, l'état distant de `main`, les règles applicables et l'absence de protection de cette branche ont été vérifiés avant le commit demandé. Le commit de cette étape contient uniquement :

- `preparer_dataset.py` : code, questions originales et localisateurs de source ; aucun extrait de fabricant embarqué ;
- `docs/dataset.md` : format, répartition, méthode et contrôles.

Les JSONL, le registre d'autorisation/revue, les images des pages et les extraits restent sous `resultats/`, déjà ignoré par `.gitignore`. Aucun nouveau PDF, extrait ou fichier de données n'est ajouté à Git. Les anciens fichiers de démonstration déjà suivis restent inchangés.

## Format des exemples

Une ligne JSONL conserve la structure attendue par l'entraîneur :

```json
{
  "id": "e01",
  "query": "<question technique originale>",
  "split": "train",
  "verified": true,
  "reviewer": "Codex (agent)",
  "human_reviewed": false,
  "verification": {
    "reviewer_type": "agent_source_review",
    "expert_review": false,
    "positive_rationale": "<raison de la pertinence>",
    "negative_rationale": "<raison de la non-réponse>"
  },
  "candidates": [
    {
      "id": "<identifiant du passage>",
      "document": "<nom du manuel.pdf>",
      "page": 3,
      "type": "texte",
      "text": "<extrait conservé uniquement dans le fichier local>",
      "relevance": 1,
      "source_sha256": "<empreinte complète du PDF>",
      "document_group": "<groupe du manuel>",
      "source_selector": {},
      "source_regions": [],
      "text_sha256": "<empreinte du texte exact>"
    }
  ]
}
```

L'exemple schématique abrège volontairement la liste : chaque exemple réel contient **un positif et au moins un négatif**. Le cas des pièces de rechange possède deux négatifs : un renvoi au SAV et le tableau de pression. Les pages sont les pages du **fichier PDF, numérotées à partir de 1**, et non la pagination imprimée.

`verified=true` signifie que les sources exactes, leurs associations et les étiquettes ont été relues par l'agent et contrôlées contre les fichiers locaux. Il ne signifie pas « validé par un expert humain ». Le registre lie la revue à l'empreinte de la question, à celle de chaque candidat et aux images des pages examinées.

## Vérification des sources et de la pertinence

**17 pages ont été examinées en texte et en rendu PNG** :

| Manuel | Pages PDF utilisées, positifs et négatifs |
| --- | --- |
| e-HM | 3, 4, 5, 6, 7 |
| CAT 2010A | 8, 10, 12, 13 |
| VIC | 7, 8, 13, 18, 19, 22, 28, 29 |

Les sélecteurs utilisent les blocs textuels, les lignes de tableaux avec leurs en-têtes ou des zones explicitement localisées. Les mots coupés en fin de ligne sont réunis ; les valeurs, unités et conditions d'application sont conservées. Les figures sont représentées par leur légende, leurs repères et le texte associé, après inspection de l'image : le cross-encoder reste textuel, sans description VLM non vérifiée ni pixels donnés au modèle.

La revue a contrôlé notamment :

- Les valeurs et unités conditionnées par le modèle, la garniture, le nombre d'étages, le régime et la charge ; la colonne voisine ne doit pas fournir la réponse.
- La distinction stockage/fonctionnement, réglage normal/défaut de pressostat, huile/graisse et figure mécanique/figure de montage.
- L'association précise symptôme–cause–solution et le caractère réellement non répondant des négatifs, même quand les termes techniques sont proches.
- Le contenu complet des candidats négatifs : ils ne doivent pas contenir ailleurs la réponse positive.

Corrections faites avant approbation : recadrage du passage EPR/EPDM et retrait de la réponse qui contaminait son négatif ; remplacement d'un négatif trop éloigné par une autre ligne de garniture ; précision d'une question d'aspiration pour éviter le remède commun d'amorçage ; remplacement d'une question de niveau d'huile ambiguë par la consigne explicite de rinçage ; formulation « ne pas dépasser PN » pour conserver l'égalité permise ; conservation du calibre de rallonge indiqué sans conversion inventée en mm².

Les raisons de pertinence et de non-réponse sont conservées pour chacune des 28 questions dans le registre local. Les rendus des 17 pages sont conservés avec leurs empreintes dans `review-pages/`.

## Contrôles obtenus

| Contrôle | Résultat |
| --- | ---: |
| Questions / positifs / négatifs | 28 / 28 / 29 |
| Paires question–passage | 57 |
| Passages distincts | 51 |
| Réutilisations de passages pour d'autres questions du même ensemble | 6 |
| Champs obligatoires manquants | 0 |
| Questions ou identifiants dupliqués | 0 |
| Fuites de document ou de groupe entre ensembles | 0 |
| Passages identiques entre ensembles | 0 |
| Quasi-doublons textuels inter-ensembles détectés | 0 |

Les réutilisations dans un même ensemble sont intentionnelles : le rôle pertinent/non pertinent dépend de la question. Un même texte positif et négatif dans une seule question est refusé.

La recherche de quasi-doublons compare des ensembles de cinq mots consécutifs, après normalisation, sans nom de fichier ni numéro de page ajoutés au texte. Elle refuse un recouvrement d'au moins 85 % du plus petit ensemble, lorsque chacun contient au moins huit séquences. Ce contrôle lexical ne garantit pas l'absence de toute paraphrase ou de tout contenu sémantique commun ; il devra être complété sur un corpus plus large.

`--check` reconstruit les candidats depuis les PDF, contrôle les autorisations, la revue, les images, les champs, les doublons, la séparation et les empreintes des fichiers générés. Une modification de question, de source ou de rendu exige une nouvelle revue. Les trois ensembles doivent être non vides.

Résultat des tests exécutés : **281 tests réussis**, soit les **251 tests du dépôt et 30 contrôles locaux du préparateur**, en 23,21 s. Les contrôles locaux couvrent les champs manquants, les doublons, les alias de document, les copies et quasi-copies inter-ensembles, le retrait d'autorisation, une question modifiée après revue, une image modifiée, une page invalide et une sortie hors du dossier local prévu. Le chargement par `entrainer_reranker.lire` et la validation en mode pilote ont aussi réussi ; le refus hors `--demo` sous 800 questions a été confirmé.

## Fichiers locaux et reproduction

Répertoire : `resultats/datasets/reranker-v1/`.

- `train.jsonl`, `validation.jsonl`, `test.jsonl` : ensembles séparés ;
- `manifest.json` : versions, répartition, compteurs, modalités et empreintes ;
- `review.json` et `review-pages/` : consentements locaux, revue des exemples et rendus examinés ;
- `preview.jsonl` : prévisualisation explicitement non vérifiée ;
- `test_preparation_local.py` : contrôles locaux conservés hors Git.

Sur ce poste, avec le registre déjà complété :

```sh
uv run python preparer_dataset.py
uv run python preparer_dataset.py --check
uv run pytest -q resultats/datasets/reranker-v1/test_preparation_local.py tests
```

Sur un autre poste, commencer par `--init-review`, confirmer localement les droits pour les mêmes empreintes, puis lancer `--preview`. Examiner les pages rendues et chaque paire, consigner les raisons de pertinence, les empreintes de questions/candidats et des rendus avant la génération vérifiée. Le script ne crée pas automatiquement une autorisation ni une approbation d'annotation. Un registre existant n'est jamais écrasé par `--init-review`.

Pour l'entraînement ultérieur, utiliser explicitement `train.jsonl` et `validation.jsonl` ; garder `test.jsonl` pour l'évaluation finale. Les chemins par défaut de l'entraîneur pointent toujours sur l'ancienne démonstration. La taille du pilote, l'unique manuel par ensemble, les figures représentées par du texte et l'absence de revue experte imposent d'élargir et de faire relire les annotations avant une conclusion de qualité ou un entraînement final.
