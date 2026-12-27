# Validation de la démonstration Docker

## Périmètre

Contrôles effectués le 27 décembre 2026 sur le poste local avec Docker Desktop,
Ollama sur le Mac et les données de démonstration existantes. Aucun déploiement
distant ni publication d'image n'a été effectué. Les volumes et tickets
existants ont été conservés ; seul le manuel de démonstration autorisé a été
réindexé pour vérifier le parcours d'import.

La configuration utilise Qdrant/BGE-M3, Qwen3 4B et Moondream. PGVector est
également démarré pour conserver l'option existante. Le reranker adapté reste
désactivé, conformément aux résultats de son évaluation.

## Résultats observés

| Contrôle | Résultat |
| --- | --- |
| Construction `uv sync --locked --no-dev` dans Docker | Réussie |
| Configuration Compose avec profils `integrated` et `telegram` | Valide |
| API et Streamlit | Sains, ports locaux 8000 et 8501 |
| Qdrant et PostgreSQL | Démarrés, données existantes conservées |
| Ollama depuis l'API Docker | Accessible via `host.docker.internal:11434` |
| Modèles locaux | BGE-M3, Qwen3 4B, Moondream et Nomic présents |
| API sans identité | Refus HTTP 401 |
| Document non autorisé | Refus HTTP 403 |
| Identité et manuel autorisés | Retrouvés |
| Historique et tickets MCP | Lecture réelle des données simulées réussie |
| Pièces de rechange | Pièces originales, bon document, page PDF 3 |
| Import et analyse du manuel Goulds e-HM | 8 pages, 6 tableaux, 3 images |
| Réindexation de la même version via l'API Docker | 30 passages et 3 images, compteurs inchangés |
| Streamlit AppTest sur l'API Docker réelle | Connexion et sélection du manuel réussies |
| CLIP dans Docker | Chargement hors ligne et encodage image 512 dimensions réussis |
| Telegram dans Docker | Connexion à `@MaintiDocCamel_bot` réussie |
| Secrets embarqués dans l'image | Aucun `.env` ni dossier `.secrets` |

Le premier rapport `resultats/verification-docker.json` contient dix contrôles
HTTP réussis et la réponse documentaire réelle. Après recréation avec le cache
natif, `resultats/verification-docker-demarrage.json` confirme les huit
contrôles sans nouvelle génération. L'analyse PDF est enregistrée dans
`resultats/verification-docker-pdf.json`. Une réindexation complète du même
manuel via `/documents` a ensuite réussi : les compteurs Qdrant avant/après
restent à 30 passages et 3 images, sans ajout de doublons. Son bilan est dans
`resultats/verification-docker-indexation.json`. Ces rapports restent hors Git.

## Corrections apportées au lancement

- Le cache Hugging Face est conservé dans le volume Docker
  `huggingface_cache`, monté sur `/tmp/huggingface`.
- Le dossier de cache créé dans l'image permet aux UID/GID du poste de l'utiliser.
  Les calculs CPU sont limités à quatre threads OpenMP/MKL dans l'API.
- L'API attend le démarrage de Qdrant et la santé PostgreSQL. Streamlit possède
  maintenant son propre contrôle HTTP de santé, utilisé par `--wait`.
- L'ancienne API et le bot lancés hors Docker ont été arrêtés avant le passage
  aux conteneurs, pour éviter un conflit de port ou de polling Telegram.

Le premier essai d'un cache CLIP partagé depuis le Mac a échoué : liens sortant
du dossier monté, puis erreur de lecture `EINVAL` sur le gros fichier de poids.
Les poids déjà présents localement ont été transférés dans le volume Docker
natif. Le chargement a ensuite été vérifié avec `HF_HUB_OFFLINE=1`, en encodant
une image de test. Le modèle et ses dimensions restent inchangés. Un poste neuf
doit précharger ce cache ; cette validation hors ligne n'est pas un essai de
téléchargement depuis un cache vierge.

## Reproduction et portée

Le lancement, les prérequis, le contrôle HTTP et le déroulé de présentation sont
dans [demonstration.md](demonstration.md). Le script
`scripts/verifier_deploiement.py` ne crée pas de ticket et ne réindexe pas les
documents. L'import, l'analyse et la réindexation ont été vérifiés séparément.

AppTest valide le rendu Streamlit et ses appels réels à l'API, sans être une
session manuelle dans un navigateur. Les échanges Telegram et les validations
humaines précédents sont décrits dans [validation-telegram.md](validation-telegram.md).
Après le passage dans Docker, la connexion du bot a été retestée ; tous les
scénarios Telegram n'ont pas été rejoués dans ce nouveau conteneur.

Ces contrôles valident une démonstration locale sur un manuel, pas la qualité
générale du RAG ou un service de production. L'entraînement final, l'extension
du corpus et la revue métier restent distincts de cette vérification.
