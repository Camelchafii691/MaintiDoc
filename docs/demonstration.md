# Démonstration locale MaintiDoc

## Préparer le poste

Depuis la racine de MaintiDoc, démarrer Docker Desktop et Ollama. Le fichier
`.env` sélectionne le stockage ; la démonstration vérifiée utilise Qdrant,
BGE-M3, Qwen3 4B, Moondream et le classement sans reranker adapté.

```bash
open -a Docker
open -a Ollama
ollama list
mkdir -p resultats models
export MAINTIDOC_UID=$(id -u)
export MAINTIDOC_GID=$(id -g)
docker compose --profile integrated up -d --build --wait
docker compose ps
```

Les identités déjà autorisées sont lues dans `.secrets/identities.json`.
Ne pas les réinitialiser pour une nouvelle démonstration. Les données et
modèles locaux restent dans les volumes et dossiers montés existants.
Les secrets sont exclus de la construction de l'image et du dépôt.

Ollama fonctionne sur le Mac ; les conteneurs le joignent via
`host.docker.internal:11434`. Les modèles doivent être présents localement.
CLIP est chargé dans le volume persistant Docker `huggingface_cache` :

```bash
docker compose exec -T api python -c 'from recherche_images import charger_clip; charger_clip(); print("CLIP prêt")'
```

Le premier chargement du cache nécessite Internet. Le cache reste disponible
après recréation du conteneur. La construction utilise les dépendances de
`uv.lock` et les roues PyTorch CPU de Linux ; le fine-tuning n'est pas exécuté
par les conteneurs de démonstration.

## Vérifier le démarrage

```bash
.venv/bin/python scripts/verifier_deploiement.py
```

Le contrôle utilise la seule identité locale, ou `--user identifiant` si
plusieurs sont configurées. Il vérifie la santé API et Streamlit, les refus
d'accès, le manuel Goulds e-HM, la lecture de l'historique et des tickets MCP
simulés, puis la réponse sur les pièces originales à la page PDF 3.
Le rapport détaillé reste local dans `resultats/verification-docker.json`.
La commande ne crée aucun ticket et ne réindexe pas les documents.
`--skip-generation` limite le contrôle au démarrage et aux lectures.

Les contrôles HTTP et AppTest ne remplacent pas un examen du rendu dans un
navigateur ou une vérification technique du contenu des manuels.

## Déroulé de présentation

1. Ouvrir [Streamlit](http://127.0.0.1:8501). En mode Docker, saisir la clé de
   son identité locale dans le champ prévu ; ne pas projeter le fichier des
   identités ou le jeton du bot. Sélectionner le manuel Goulds e-HM autorisé.
2. Importer le PDF local correspondant et utiliser « Analyser le PDF » pour
   montrer texte, tableaux et images. L'indexation est réservée aux PDF déjà
   autorisés. « Indexer le PDF » recalcule les embeddings et remplace l'index
   de cette même version ; cette opération peut être préparée avant l'oral.
3. Poser « Selon la section Spare parts, quelles pièces faut-il utiliser ? ».
   Vérifier les pièces originales, le nom du PDF et la page PDF 3, puis ouvrir
   l'extrait justificatif. Les pages citées sont celles du fichier PDF.
4. Poser la question d'entretien et celle du démarrage sans débit. Montrer
   les références à la page PDF 7 et la conservation de la ligne de dépannage.
5. Envoyer une photo sans modèle : la réponse doit demander des précisions
   sans citations hors sujet. Pour le parcours avec photo identifié, préciser
   réellement le modèle Goulds e-HM dans la légende et interroger le manuel.
   Ce second cas ne démontre pas une identification autonome par l'image.
6. Montrer l'historique et les tickets de `POMPE-01`, explicitement simulés.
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

```bash
docker compose --profile integrated --profile telegram stop
```

L'arrêt conserve les documents indexés, tickets, brouillons et caches pour
la prochaine session. Cette configuration est une démonstration locale ;
elle ne constitue pas un déploiement public avec TLS ou identité d'entreprise.

Le fine-tuning présenté est un essai de démonstration sur 28 questions. Les
limites et résultats sont détaillés dans [fine-tuning-reranker.md](fine-tuning-reranker.md).
