# Démonstration locale MaintiDoc

## Reprendre une démonstration existante sur Mac

Préparer la [fiche de présentation](fiche-demo.md) avant de partager l’écran.
Le poste utilisé dispose de Docker Desktop, Ollama, Qdrant, BGE-M3, Qwen3 4B
et Moondream. Le reranker adapté est désactivé. Les identités et le PDF
autorisé sont déjà configurés. Conserver ces fichiers privés.

Dans Terminal, ouvrir le dossier du projet et vérifier les services.

```sh
cd "$HOME/Documents/MaintiDoc"
open -a Docker
open -a Ollama
```

Attendre que Docker Desktop soit prêt, puis exécuter ce bloc.

```sh
ollama list
docker compose --profile integrated ps -a
```

Si les conteneurs existent et sont arrêtés, les relancer avec
`docker compose --profile integrated start postgres qdrant api web`.
Si les quatre services fonctionnent déjà, passer aux contrôles.
La commande `start` conserve les conteneurs et ne reconstruit aucune image.
Les correctifs copiés dans un conteneur disparaissent à sa recréation.
Avant de recréer les services, prévoir de l’espace disque, vérifier que les
fichiers du projet sont disponibles localement et reconstruire depuis le commit voulu.
Le démarrage de conteneurs existants ne valide pas une installation neuve.

## Première installation uniquement

Suivre les [instructions d’installation](../README.md#installation-locale)
pour la configuration, les identités, les modèles et les dépendances.
Pour une exécution intégrée, utiliser les [commandes Docker](../README.md#déploiement-compose-intégré).
Ne pas lancer en parallèle une seconde API ou interface sur les mêmes ports.
Importer et indexer le manuel autorisé avant le contrôle complet.
Les PDF tiers, les clés et les index privés ne sont pas fournis par GitHub.

Ollama fonctionne sur le Mac. Les conteneurs le joignent via
`host.docker.internal:11434`. Les modèles doivent être présents localement.
Pour la partie photo facultative, préparer CLIP dans le volume Docker `huggingface_cache`.

```bash
docker compose exec -T api python -c 'from recherche_images import charger_clip; charger_clip(); print("CLIP prêt")'
```

Le premier chargement du cache nécessite Internet. Le cache reste disponible
après recréation du conteneur. La construction utilise les dépendances de
`uv.lock` et les roues PyTorch CPU de Linux ; le fine-tuning n'est pas exécuté
par les conteneurs de démonstration.

## Vérifier le démarrage

```sh
curl -fsS --max-time 5 http://127.0.0.1:8000/health
curl -fsS --max-time 5 http://127.0.0.1:8501/_stcore/health
```

L’API doit indiquer `"status":"ok"` et `"maintenance":"simulation"`.
Streamlit doit répondre `ok`. Vérifier ensuite les droits et les données.

```sh
.venv/bin/python scripts/verifier_deploiement.py --skip-generation --user technicien-demo --output resultats/controle-demo.json
```

Si l’environnement du projet reste bloqué, interrompre avec Ctrl+C.
Sur le Mac de démonstration, cette commande fonctionne aussi avec Anaconda et HTTPX.

```sh
/opt/anaconda3/bin/python scripts/verifier_deploiement.py --skip-generation --user technicien-demo --output resultats/controle-demo.json
```

Attendre **huit contrôles OK**, dont la présence du manuel, les deux refus
d’accès attendus et la lecture des données simulées de POMPE-01.
Adapter `--user` à l’identité autorisée si elle diffère. Le rapport local
`resultats/controle-demo.json` est remplacé à chaque exécution.
Retirer `--skip-generation` pour tester aussi la citation de la page 3 sur
les pièces de rechange et l’absence de brouillon. Ce test peut prendre une minute.
Il ne crée aucun ticket et ne réindexe rien.

En cas d’échec, vérifier le service concerné avec
`docker compose --profile integrated ps -a`. Si le manuel manque, contrôler
l’identité et la version indexée avant de poursuivre. Ne pas projeter les
journaux, les clés ou le fichier des identités.

## Déroulé de présentation

Suivre les [trois questions et les contrôles visuels](fiche-demo.md).
Les contrôles HTTP ne vérifient pas le rendu dans le navigateur.

### Extensions facultatives

1. Importer le PDF local correspondant et utiliser « Analyser le PDF » pour
   montrer texte, tableaux et images. L'indexation est réservée aux PDF déjà
   autorisés. « Indexer le PDF » recalcule les embeddings et remplace l'index
   de cette même version ; cette opération peut être préparée avant l'oral.
2. Poser « Selon la section Spare parts, quelles pièces faut-il utiliser ? ».
   Vérifier les pièces originales, le nom du PDF et la page PDF 3, puis ouvrir
   l'extrait justificatif. Les pages citées sont celles du fichier PDF.
3. Envoyer une photo sans préciser le modèle. La réponse doit demander des précisions
   sans citations hors sujet. Pour le parcours avec photo identifié, préciser
   réellement le modèle Goulds e-HM dans la légende et interroger le manuel.
   Ce second cas ne démontre pas une identification autonome par l'image.
4. Montrer l'historique et les tickets de `POMPE-01`, explicitement simulés.
   Préparer un brouillon, relire son contenu, puis approuver ou annuler par
   une action distincte. L'approbation ajoute un ticket fictif persistant.
   Les brouillons terminés ne proposent plus les anciennes actions.

## Ajouter le client Telegram dans Docker

Arrêter le bot lancé dans un terminal avant cette commande : un même bot
ne doit pas avoir deux clients de polling actifs. Le jeton et l'association
du compte doivent déjà être configurés localement.

```bash
docker compose --profile integrated --profile telegram up -d --wait
docker compose --profile integrated --profile telegram ps
```

Dans la conversation privée, utiliser `/start`, `/documents`, puis `/use`
avec le nom exact du PDF autorisé. Les deux parcours photo et les commandes
de tickets sont décrits dans [validation-telegram.md](validation-telegram.md).
Après redémarrage, sélectionner de nouveau le document ; les tickets et
brouillons persistent côté backend.

## Après la présentation

Si ces services ont été démarrés uniquement pour la présentation, les arrêter avec la commande suivante. Sinon, laisser les services existants actifs.

```bash
docker compose --profile integrated stop web api qdrant postgres
```

Si Telegram a été lancé pour la séance, l’arrêter au préalable avec
`docker compose --profile integrated --profile telegram stop telegram`.
L’arrêt conserve les documents indexés, tickets, brouillons et caches pour
la prochaine session. Cette configuration est une démonstration locale ;
elle ne constitue pas un déploiement public avec TLS ou identité d'entreprise.

Le fine-tuning présenté est un essai de démonstration sur 28 questions. Les
limites et résultats sont détaillés dans [fine-tuning-reranker.md](fine-tuning-reranker.md).
