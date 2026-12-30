# MaintiDoc

Assistant documentaire multimodal pour les techniciens de maintenance : PDF, tableaux, figures, photos, réponses sourcées, historique MCP et tickets **créés seulement après approbation humaine**. Le service de maintenance fourni est une simulation locale ; aucun équipement n’est piloté.

Le socle de la première partie est conservé : LlamaIndex/PyMuPDF, Nomic via Ollama, PGVector, OpenCLIP, descriptions Moondream, Qwen et LangChain. Les étapes suivantes l’étendent dans une seule application.

## Présenter MaintiDoc en cinq minutes

Sur un poste déjà configuré, suivre le [guide de démonstration](docs/demonstration.md)
puis ouvrir la [fiche à garder sous les yeux](docs/fiche-demo.md).
La démonstration utilise le manuel Goulds e-HM déjà indexé et le service de maintenance simulé.
Une nouvelle installation demande aussi les modèles, le PDF autorisé et une identité locale.

| Question | Résultat mesuré | Limite |
|---|---|---|
| Les réponses sont-elles justifiées ? | [5 réponses sourcées et 5 abstentions sans citation](docs/evaluation-reponses.md) sur 10 questions e-HM après correction | Ces questions ont servi à corriger le système. |
| Retrouve-t-on la bonne page sur un autre manuel ? | [3/8 au premier rang et 5/8 parmi les trois premières](docs/evaluation-pages.md) sur Goulds VIC | Évaluation du texte et des tableaux sur un seul manuel tenu à part. |

## Premier lot de manuels de maintenance

Le dossier [corpus](corpus/README.md) décrit cinq manuels de pompes et cinq de compresseurs : fabricant, modèle, version, provenance, empreinte SHA256 et pages de contrôle. Les PDF tiers sont conservés localement sous `documents/pompes/` et `documents/compresseurs/`, sans être publiés sur GitHub.

```sh
uv run python scripts/preparer_corpus.py --download
uv run python scripts/preparer_corpus.py --check
```

La récupération ne modifie ni les identités, ni leurs droits d’accès, ni les index. Les points à confirmer avec le professeur — PGVector ou Qdrant/BGE-M3, volume final et autorisations du corpus — sont préparés dans [validation-attendue.md](corpus/validation-attendue.md). Ce lot de dix documents prépare le corpus final ; il ne constitue pas encore les 30 à 50 documents autorisés demandés dans la feuille de route.

| Étape | Ajout |
| --- | --- |
| 2 — fine-tuning | Fusion texte/images par rangs réciproques, reranker optionnel initial/adapté, entraînement reproductible, nDCG@5 et MRR@10, sorties Pydantic |
| 3 — agentique/MCP | Outils MCP authentifiés, workflow LangGraph persistant, brouillon, interruption, approbation du contenu exact, annulation, idempotence |
| 4 — clients/sécurité | API FastAPI commune, Streamlit, bot Telegram, identités et autorisations serveur, limites de fichiers/appels, Compose, tests |

## Installation locale

Prérequis : Python 3.13+, `uv`, Docker avec Compose, Ollama. Depuis la racine :

```sh
uv sync --locked
cp .env.example .env
uv run python scripts/initialiser_demo.py
ollama pull qwen3:4b
ollama pull nomic-embed-text
ollama pull moondream:1.8b
docker compose up -d --wait postgres
uv run --env-file .env python scripts/initialiser_base.py
```

Le script d’identité ne remplace aucun fichier existant. Il crée une clé privée dans `.secrets/identities.json` (champ `users[0].api_key`), avec accès aux deux PDF présents dans `documents/` et aux équipements fictifs `POMPE-01` et `COMPRESSEUR-01`. Ce fichier est ignoré par Git et Docker.

Dans deux terminaux :

```sh
uv run --env-file .env uvicorn api:app --host 127.0.0.1 --port 8000
```

```sh
uv run --env-file .env streamlit run app.py
```

Ouvrir http://localhost:8501 et saisir la clé personnelle. Documentation API : http://localhost:8000/docs. Dans **Authorize**, saisir cette même clé Bearer. `/health` est public ; toutes les routes métier exigent une identité.

### Lancer sur son Mac sans copier la clé

Garder l’API lancée dans le premier terminal. Dans le second, remplacer la commande Streamlit par :

```sh
uv run --env-file .env python lancer_web.py
```

Ouvrir http://localhost:8501 : l’identité configurée dans le fichier privé est utilisée automatiquement. Aucun secret n’est affiché ni ajouté à la commande. Le lancement est limité à `127.0.0.1` et l’API continue de vérifier les permissions. Avec plusieurs identités, préciser `--user identifiant`. Ce mode donne accès à l’identité choisie aux personnes qui utilisent cette interface sur le Mac ; le lancement Streamlit habituel conserve la saisie de clé.

Pour un nouveau PDF, un administrateur ajoute à `documents` de l’identité son identifiant versionné : `<nom-sans-extension>-<12 premiers caractères SHA256 du fichier>.pdf`. L’import vérifie cette autorisation avant toute indexation. Une modification du fichier produit une nouvelle version, à autoriser à son tour. Il n’y a aucun accès global implicite aux documents.

### Choisir le stockage documentaire

`MAINTIDOC_STORAGE=pgvector` (valeur par défaut) conserve PostgreSQL et Nomic, avec les index existants. `MAINTIDOC_STORAGE=qdrant` utilise BGE-M3 via Ollama pour les textes et les descriptions, et conserve OpenCLIP ViT-B-32 pour les images. Pour activer Qdrant dans `.env` :

```dotenv
MAINTIDOC_STORAGE=qdrant
QDRANT_URL=http://127.0.0.1:6333
QDRANT_API_KEY=
MAINTIDOC_QDRANT_PREFIX=maintidoc
MAINTIDOC_BGE_MODEL=bge-m3
```

```sh
ollama pull bge-m3
docker compose up -d qdrant
uv run --locked --env-file .env python scripts/verifier_stockage.py documents/manuel-maintenance-Goulds-e-HM.pdf
```

Le script sélectionne une identité déjà autorisée pour la version exacte du PDF (`--user` permet de préciser laquelle), importe deux fois le manuel et vérifie les compteurs, les recherches texte/image/photo, la page 3, une réponse sourcée et le refus d'un document non autorisé. Il écrit un rapport local dans `resultats/verification-stockage-qdrant.json`. Le contrôle de page et la question de ce script sont propres au manuel Goulds de démonstration.

Les collections `<préfixe>_passages` et `<préfixe>_images` sont créées au premier import avec des vecteurs de 1024 dimensions pour BGE-M3 et 512 pour CLIP. Chaque point conserve le document versionné, l'empreinte SHA256 complète comme version, la page PDF et le type de contenu. Les identifiants stables remplacent les points à la réindexation, puis les segments devenus inutiles sont supprimés. Les écritures entre collections ne sont pas transactionnelles : un import interrompu doit être relancé. Les recherches filtrent le document exact et `/documents` filtre les autorisations de l'identité.

Les index des deux stockages sont indépendants : un changement de mode nécessite un import dans le stockage choisi. Pour revenir à PGVector, définir `MAINTIDOC_STORAGE=pgvector`, démarrer `postgres`, initialiser son schéma si nécessaire et redémarrer l'API. Pour vérifier son index existant sans le modifier :

```sh
MAINTIDOC_STORAGE=pgvector uv run --env-file .env python scripts/verifier_stockage.py documents/manuel-maintenance-Goulds-e-HM.pdf --skip-index
```

En Docker intégré, l'API utilise automatiquement `http://qdrant:6333`. Les variables `.env` sont chargées avec `uv run --env-file .env` pour les commandes locales ; redémarrer l'API après leur modification.

OpenCLIP télécharge ses poids à la première indexation. Après mise en cache, `HF_HUB_OFFLINE=1` interdit les téléchargements Hugging Face. Les trois modèles Ollama doivent aussi être déjà disponibles.

Les empreintes des modèles utilisés sont enregistrées dans `modeles.lock.json` ; `uv run --env-file .env python scripts/verifier_modeles.py` contrôle les modèles Ollama installés. Le reranker initial est fixé à une révision Hugging Face précise. Le prompt de l’agent est versionné dans `agent_maintenance.py`.

### Docker sur ce Mac

Si `docker compose` est introuvable mais Docker installé, le binaire Compose peut se trouver à :

```sh
/Applications/Docker.app/Contents/Resources/cli-plugins/docker-compose version
```

Démarrer Docker Desktop avant les commandes. Les anciennes installations déplacées depuis `/Volumes/Docker` peuvent laisser des raccourcis de plugins invalides.

## Démonstration complète

1. Sélectionner la version e-HM déjà indexée. Pour une première utilisation, importer et indexer `documents/manuel-maintenance-Goulds-e-HM.pdf` avec les autorisations nécessaires.
2. Demander : « Selon la section Spare parts, quelles pièces faut-il utiliser ? » Vérifier la référence à la page 3 du fichier PDF.
3. Joindre une photographie et demander les références pertinentes. Une ressemblance visuelle ne prouve ni le modèle ni le diagnostic ; l’assistant peut demander une clarification.
4. Consulter l’historique de `POMPE-01`, puis préparer un brouillon via le formulaire ou demander explicitement à l’agent de le préparer.
5. Lire l’équipement, le titre et le constat. Aucun ticket n’existe à ce stade.
6. Cocher l’approbation du contenu exact et cliquer **Approuver et créer**, ou **Annuler le brouillon**.
7. Vérifier le ticket dans la liste. Répéter l’approbation renvoie le même ticket.

Les pages sont celles du fichier PDF, pas nécessairement la pagination imprimée.

## Étape 2 : entraînement et comparaison

```sh
uv run python preparer_dataset.py
uv run --extra training python entrainer_reranker.py --demo --steps 8 --output models/reranker-maintidoc-demo
uv run --extra training python evaluer_reranker.py --adapted models/reranker-maintidoc-demo
```

Le dossier de sortie d’un entraînement doit être nouveau pour conserver les versions. Un manifeste enregistre le modèle initial, la graine, le nombre de questions et les étapes. Les poids restent locaux et ne sont pas versionnés par Git.

Le petit jeu fourni contient **12 questions d’entraînement et 4 d’évaluation** sur le manuel e-HM, avec candidats et références de page. `verified=false` signale qu’une validation experte reste nécessaire. C’est un essai technique, pas le corpus final demandé de 800 à 1 500 exemples vérifiés.

Pour le corpus final, conserver le même format JSONL : `id`, `query`, `verified`, `reviewer`, `candidates` contenant `id`, `document`, `page`, `text`, `relevance` (0/1). Ajouter des négatifs difficiles, faire vérifier les jugements par un annotateur et séparer les questions, idéalement les documents/équipements, entre train et évaluation. Sans `--demo`, l’entraînement refuse les corpus de moins de 800 questions ou non vérifiés.

```sh
uv run --extra training python entrainer_reranker.py \
  --train datasets/train.jsonl --evaluation datasets/evaluation.jsonl \
  --epochs 2 --output models/reranker-maintidoc-v1
uv run --extra training python evaluer_reranker.py \
  --dataset datasets/evaluation.jsonl --adapted models/reranker-maintidoc-v1
```

Choix du reranker via `.env` : `MAINTIDOC_RERANKER=none`, `initial` ou `adapted`. Pour `adapted`, fournir `MAINTIDOC_RERANKER_PATH`. Installer l’option `training` pour les modes initial/adapté. Redémarrer l’API après changement. Le mode par défaut reste `none` ; aucun gain n’est présumé. Voir [les mesures et limites](docs/evaluation.md).

## Étape 3 : workflow et MCP

Le serveur `serveur_mcp.py` expose :

- `get_equipment_history(equipment_id)` ;
- `get_open_tickets(equipment_id)` ;
- `create_ticket(equipment_id, title, description, approval_token)`.

Le client MCP lance un processus stdio local avec l’identité authentifiée par le backend. Le serveur revalide lui-même les permissions. Ne pas exposer ce serveur de démonstration en HTTP public sans couche d’authentification adaptée.

L’agent peut consulter et préparer ; il ne possède aucun outil de création ou d’approbation. L’API émet un jeton opaque après une action explicite de l’utilisateur, lié au brouillon immuable, à sa révision, à son propriétaire et à une expiration d’une heure. Le serveur MCP vérifie l’ensemble dans une transaction SQLite. Aucun jeton d’approbation n’est envoyé au LLM ou aux clients.

L’état LangGraph et les tickets persistent dans `resultats/workflow.sqlite3` et `resultats/maintenance-v2.sqlite3`. Ne pas supprimer ces fichiers pour redémarrer : une suppression perdrait brouillons, approbations et historique de la démonstration. Les anciens fichiers archivés ne sont pas repris automatiquement.

## Étape 4 : Telegram

Créer un bot avec BotFather et renseigner `MAINTIDOC_TELEGRAM_TOKEN` dans `.env`. Créer `.secrets/telegram-identities.json`, associant chaque ID Telegram autorisé à **sa propre clé API** :

```json
{"123456789": "CLE_API_PERSONNELLE"}
```

```sh
uv run --env-file .env python bot_telegram.py
```

Le bot accepte uniquement les conversations privées : `/start`, `/documents`, `/use nom.pdf`, `/ask question`, `/history POMPE-01`, `/tickets POMPE-01`, `/create_ticket POMPE-01 | Titre | Constat`, `/draft identifiant`, `/approve identifiant`, `/cancel identifiant`. Envoyer une photo avec une question en légende pour l’analyse.

L’approbation exige que le bot ait d’abord affiché le contenu exact du brouillon. Après un redémarrage, utiliser `/draft identifiant` avant `/approve`. Le backend vérifie toujours le propriétaire et ses permissions. Aucun bot réel n’est activé sans token et association de compte.

### Déploiement Compose intégré

Ollama tourne sur l’hôte et doit être accessible depuis Docker via `host.docker.internal:11434`. Précharger les modèles ci-dessus. PostgreSQL, l’API et Streamlit sont lancés ensemble :

```sh
mkdir -p resultats models
export MAINTIDOC_UID=$(id -u)
export MAINTIDOC_GID=$(id -g)
docker compose --profile integrated up -d --build --wait
uv run --env-file .env python scripts/initialiser_base.py
```

L’UID/GID permet au conteneur de lire les secrets et d’écrire dans les dossiers privés de l’utilisateur. L’image utilise les roues PyTorch CPU sous Linux. Les poids CLIP sont mis en cache dans `/tmp/huggingface`, conservé dans le volume Docker `huggingface_cache`. Le premier chargement nécessite Internet ; les suivants réutilisent ce cache, y compris après recréation du conteneur. Le volume évite de lire les gros poids à travers le partage de fichiers du Mac.

Pour ajouter Telegram : `docker compose --profile integrated --profile telegram up -d`. Les ports API, Web et PostgreSQL sont liés à `127.0.0.1`. Pour un déploiement distant, ajouter TLS et une authentification organisationnelle, gérer les secrets, sauvegardes et restrictions réseau ; la configuration fournie cible une démonstration locale.

Après le démarrage, `.venv/bin/python scripts/verifier_deploiement.py` contrôle les services locaux, les autorisations, les lectures MCP et une réponse avec document et page, sans créer de ticket. Le rapport reste dans `resultats/verification-docker.json`. Le déroulé complet et les commandes d'arrêt sont dans [docs/demonstration.md](docs/demonstration.md), les résultats observés dans [docs/validation-docker.md](docs/validation-docker.md).

## Vérifications

```sh
uv run pytest -q
uv run --env-file .env python scripts/verifier_integration.py
```

La suite inclut 150 combinaisons d’autorisations, les approbations absentes/expirées/annulées, le contenu et le propriétaire incorrects, l’idempotence, le MCP réel en sous-processus, les citations inventées, les limites de requêtes/fichiers, les identités Telegram et le parcours Streamlit. Les injections sont des tests déterministes de frontières d’outils, pas une preuve de robustesse du LLM sur tout prompt.

Le second script utilise réellement Ollama, PGVector et MCP et crée un **ticket fictif de test** après simulation d’une action d’approbation. Il ne faut pas le lancer contre un service réel. Les observations sont enregistrées dans `docs/verification-integration.json`.

Architecture, limites de confiance et graphe : [docs/architecture.md](docs/architecture.md). Résultats expérimentaux et travail restant : [docs/evaluation.md](docs/evaluation.md).
