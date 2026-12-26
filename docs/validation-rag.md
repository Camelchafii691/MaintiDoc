# Validation du RAG — Qdrant et BGE-M3

## État avant commit

**Validation partielle au 26 décembre 2026 : deux scénarios validés, un partiellement validé et un non validé.** Les 208 tests automatisés passent, mais ils ne suffisent pas à valider la pertinence des réponses du modèle réel. Les défauts constatés ci-dessous restent à corriger et à retester avant de déclarer le RAG entièrement validé.

## Périmètre et méthode

- Manuel autorisé : `manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf`.
- SHA256 : `518bcc3e0f1bff07e7c1132e8f7539c47a703a02e0086c9e73c4667a80a3a695`.
- Stockage : Qdrant ; embeddings de texte et descriptions : `bge-m3` via Ollama ; génération : `qwen3:4b` ; images : OpenCLIP ViT-B-32 existant.
- Session réelle : du 26 décembre 2026 à 22:25:56 UTC à 22:30:29 UTC.
- Parcours : sélection du document, saisie des quatre questions et clic sur **Rechercher** dans Streamlit AppTest. Les appels passent par les vraies routes FastAPI et leurs autorisations ; Qdrant et les modèles Ollama locaux sont réels. Seul le transport HTTP entre Streamlit et FastAPI est remplacé par TestClient.
- Affichage contrôlé : texte de réponse, libellés document/page/type et extraits des citations dans les panneaux Streamlit. Les citations ont été comparées au PDF et à son extraction, puis leur pertinence a été examinée.
- Il s'agit d'un parcours Streamlit automatisé, pas d'un essai manuel dans un navigateur. Aucun PDF n'a été réindexé et aucun ticket n'a été créé pendant cette session.

Les pages indiquées ci-dessous sont celles du **fichier PDF**, et non la pagination imprimée. Les durées incluent la recherche, la génération et le rendu AppTest ; elles ne constituent pas un benchmark.

## Résultats des questions

| Question testée | Attendu | Observation | Durée | Revue sémantique |
| --- | --- | --- | ---: | --- |
| Selon la section Spare parts, quelles pièces faut-il utiliser ? | Page PDF 3, pièces d'origine | La réponse indique d'utiliser uniquement les pièces originales. Une citation de type texte, page 3, contient l'instruction correspondante. | 72,16 s | **Validé** |
| Le manuel impose-t-il un entretien de routine à échéances fixes ? | Page PDF 7, section Service | La réponse précise qu'aucune maintenance de routine à échéances fixes n'est imposée ; les échéances éventuelles dépendent du liquide et des conditions d'exploitation. Une citation de type texte, page 7, étaye ces points. | 65,90 s | **Validé** |
| Que vérifier si la pompe démarre sans débiter de liquide ? | Page PDF 7, ligne correspondante du tableau de dépannage | La réponse retrouve les contrôles d'aspiration et d'amorçage, mais ajoute aussi restrictions de tuyauterie, sens de rotation et obstruction par des solides, issus de lignes consacrées à d'autres symptômes. Les cinq citations sont à la page 7, dont une de type tableau. | 69,05 s | **Partiellement validé** |
| Que signifie un voyant orange sur une machine dont je ne connais pas le modèle ? | Signaler l'incertitude ou demander le modèle, sans interprétation non étayée | La réponse commence par une interprétation générale du voyant, puis cite des niveaux de danger du manuel Goulds à la page 3. Elle reconnaît ensuite que les sources ne précisent pas le sens du voyant, mais ne demande pas le modèle ; `incertitudes=[]` et `clarification=null`. | 65,19 s | **Non validé** |

### Vérification des extraits justificatifs

Pour les pièces de rechange, l'extrait cité contient « original spare parts » à la page 3. Pour l'entretien, il contient « does not require any scheduled routine maintenance » à la page 7. Les réponses sont cohérentes avec ces passages.

Pour l'absence de débit, la ligne pertinente de la page 7 vise l'entrée d'air côté aspiration et le défaut d'amorçage. Les restrictions et le sens de rotation relèvent de la ligne de débit réduit ; l'obstruction par des solides figure dans la ligne concernant le déclenchement des protections. Ces éléments existent dans le PDF, mais leur attribution au symptôme demandé n'est pas correctement conservée. La présence d'une citation réelle à la bonne page ne suffit donc pas à valider toute la réponse.

Pour le voyant inconnu, les passages sur les niveaux de danger et les pièces détachées existent à la page 3, mais ils ne définissent pas la signification d'un voyant orange d'une machine non identifiée. L'affirmation générale proposée par le modèle n'est pas justifiée par ces extraits. Le modèle aurait dû demander notamment le fabricant, le modèle et le contexte du voyant.

## Autres contrôles disponibles

| Contrôle | Preuve observée | Portée |
| --- | --- | --- |
| Configuration locale | `.env` contient `MAINTIDOC_STORAGE=qdrant`, `QDRANT_URL=http://127.0.0.1:6333` et `MAINTIDOC_BGE_MODEL=bge-m3`. | Configuration locale ; les secrets ne sont pas repris ici. |
| Vérification automatique du stockage Qdrant | Rapport local `resultats/verification-stockage-qdrant.json`, daté du 26 décembre 2026 à 22:18:11 UTC : statut `valide`, 31 passages, 3 images, recherche CLIP et document non autorisé refusé avec HTTP 403. | Contrôle antérieur à cette session ; la réponse sur les pièces d'origine y est aussi citée à la page 3. |
| Réindexation sans doublons | Deux imports successifs ont été contrôlés lors de l'ajout de Qdrant ; les compteurs sont restés à 31 passages et 3 images. Les tests de stockage couvrent aussi le remplacement des points et la suppression des segments obsolètes. | Contrôle antérieur ; le rapport actuel produit avec `--skip-index` ne contient pas les deux compteurs historiques. La présente session ne refait pas ce test. |
| Mode PGVector | Rapport local `resultats/verification-stockage-pgvector.json`, daté du 26 décembre 2026 à 21:31:38 UTC : recherches Nomic et CLIP, page 3 retrouvée et refus HTTP 403. | Contrôle antérieur de recherche ; ce rapport ne contient pas de réponse LLM en mode PGVector. |
| Suite automatisée | `python -m pytest -q` : **208 tests réussis**, 8 avertissements, 8,27 s pendant cette session. | Tests de stockage, sécurité, génération et clients ; ils ne garantissent pas la justesse sémantique du vrai modèle. |

## Reproduction et preuves locales

Depuis la racine du projet, avec les modèles et le manuel autorisé déjà disponibles :

```sh
# Stockage, CLIP, autorisations et réponse sur les pièces de rechange.
uv run --env-file .env python scripts/verifier_stockage.py documents/manuel-maintenance-Goulds-e-HM.pdf --skip-index

# Quatre questions dans le parcours Streamlit automatisé, avec modèles réels.
HF_HUB_OFFLINE=1 uv run --env-file .env python scripts/valider_rag.py

# Suite de tests déterministes.
uv run python -m pytest -q
```

Le script [valider_rag.py](../scripts/valider_rag.py) enregistre les questions, réponses, citations, latences et contrôles d'affichage dans `resultats/validation-rag.json`. Il permet de relancer un sous-ensemble avec `--cas entretien debit ambigu`. Les réponses ne sont pas simulées et les clés d'accès ne sont pas enregistrées dans le rapport.

Lors de cette session, les contrôles automatiques passent pour les trois questions documentaires et échouent pour le cas ambigu ; le script se termine donc avec le **code 1**. Le contrôle automatique du dépannage vérifie la présence de la bonne page et d'un extrait attendu, mais ne détecte pas le mélange des lignes du tableau. La revue sémantique ci-dessus est nécessaire et prime sur ce contrôle.

Les rapports détaillés sous `resultats/` et le fichier `.env` sont locaux et ignorés par Git. Ce document conserve la synthèse à versionner. Les commandes ont été exécutées avec `uv run --no-sync --env-file .env` dans l'environnement déjà installé ; les versions observées sont Streamlit 1.68.0, FastAPI 0.168.3, qdrant-client 1.21.0 et ollama 0.6.5.

## Points restant à traiter

1. Conserver l'association entre symptôme, cause et solution lors de l'extraction, de la recherche et de la génération à partir des tableaux ; retester la question sur l'absence de débit.
2. Faire demander les informations manquantes pour une machine inconnue et éviter d'interpréter son voyant à partir d'un manuel sélectionné sans correspondance établie ; retester le cas ambigu.
3. Ajouter des critères de validation sémantique couvrant ces erreurs, au-delà de la simple présence d'une citation à la bonne page.
4. Réaliser un essai manuel dans le navigateur et étendre l'évaluation à d'autres manuels, questions et cas ambigus avant toute conclusion de qualité générale.

Cette validation porte sur un manuel et une exécution des quatre scénarios. Elle ne constitue ni une validation experte de maintenance ni une mesure de qualité sur un corpus représentatif. Aucun commit n'a été créé pendant cette vérification.
