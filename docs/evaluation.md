# Évaluation et état des livrables

## Reranker : mesures observées le 19 décembre 2026

Modèle initial : `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`. Essai CPU : graine 42, huit pas AdamW, BCEWithLogitsLoss, 12 questions d’entraînement. Quatre questions distinctes servent à l’évaluation. Modèle local : `models/reranker-maintidoc-demo`, manifeste `maintidoc-training.json`.

| Configuration | nDCG@5 | MRR@10 |
| --- | ---: | ---: |
| Sans reranker, Nomic | 0,7500 | 0,6667 |
| Reranker initial | 0,8750 | 0,8333 |
| Reranker adapté, démonstration | 0,8577 | 0,8125 |

L’adaptation courte **n’améliore pas** le reranker initial sur cet essai. Le mode adapté n’est donc pas activé par défaut. La perte moyenne d’entraînement est 0,3485 ; elle ne mesure pas la qualité en généralisation. Le calcul comparatif a pris environ 45 secondes sur l’environnement local ; ce temps comprend le chargement des modèles et ne correspond pas à une latence par question.

Détails des rangs et métriques : [mesures-reranker-demo.json](mesures-reranker-demo.json).

Ces métriques portent sur un pool fixe de cinq pages candidates du manuel e-HM, avec un jugement binaire par page. Les documents sont communs à train et évaluation ; les annotations sont marquées non vérifiées. Le pool restreint, les quatre questions et l’absence de validation experte empêchent d’en déduire une performance industrielle ou une supériorité statistique. Il faut ensuite évaluer le pipeline complet, les négatifs difficiles, les figures et des documents tenus à l’écart de l’entraînement.

## Sécurité et intégration

Résultat local : **182 tests automatisés réussis**. L’essai réel sur le manuel e-HM a produit une réponse française avec une référence à la page 3 ; la requête a pris environ **109 secondes** sur cet environnement local. La création d’un ticket fictif a été précédée de l’approbation simulée par le test, et une nouvelle approbation a renvoyé le même ticket. Voir [verification-integration.json](verification-integration.json). Une référence secondaire superflue à la page 7 a aussi été produite : la pertinence de chaque citation reste à améliorer, au-delà de son existence dans le contexte.

Les tests automatisés vérifient les frontières de confiance : permissions serveur, approbations, propriétaire et révision, reprise durable, MCP réel, références inconnues, quotas et clients. La matrice de 150 cas couvre des combinaisons utilisateur/opération/ressource ; elle ne remplace pas les quelque 150 scénarios métier multimodaux et les mesures de qualité demandés pour la soutenance.

Les tests d’injection déterministes utilisent un agent simulé pour vérifier que des instructions hostiles ne rendent pas disponibles des outils d’approbation/création et que les références inventées sont rejetées. Il reste à mesurer les refus et les erreurs du vrai LLM face à un corpus d’injections variées.

Le script `scripts/verifier_integration.py` teste une réponse Qwen sur PGVector et un ticket fictif avec action humaine simulée. Le compte-rendu JSON est généré seulement si les assertions réussissent. Le bot Telegram doit encore être essayé avec un token BotFather et un compte autorisé réels ; les tests locaux ne constituent pas une validation du réseau Telegram.

La construction Docker a été tentée en CPU. L’export de l’image a saturé le stockage disponible du Mac et a été interrompu ; Compose est validé syntaxiquement, mais le déploiement conteneurisé complet n’est pas validé dans cet environnement. Le PostgreSQL local a été relancé avec son volume intact. Prévoir davantage d’espace libre avant de reconstruire l’image.

Une question française générale sur les pièces de rechange du manuel anglais a abouti à une clarification sans citation. La démo contrôlée utilise le titre exact « Spare parts ». La récupération multilingue avec Nomic et les descriptions automatiques reste à améliorer ; la reformulation d’une requête par l’agent n’est pas garantie.

## Travail restant pour la validation pédagogique complète

- Constituer et vérifier 800 à 1 500 exemples de maintenance ; diversifier documents et équipements, séparer les jeux, puis entraîner et mesurer un modèle versionné.
- Vérifier les réponses photographiques avec plusieurs équipements, notamment les cas où un voyant ne peut pas être identifié.
- Exécuter environ 150 scénarios métier, relever la qualité des citations, les demandes de clarification, latences et consommation de ressources.
- Connecter le bot au compte Telegram autorisé et dérouler la démo photo → sources → historique → brouillon → approbation → ticket.
- Pour un environnement distant : TLS, gestion organisationnelle des identités, sauvegardes, monitoring et revue de sécurité.

Le code et les tests fournis constituent une démonstration intégrée ; ces éléments ne doivent pas être présentés comme des validations déjà obtenues.

Le test visuel réel a obtenu une observation Moondream non vide et retrouvé la même figure Transformer à la page 3 avec CLIP, en mode Hugging Face hors ligne. Voir [verification-photo.json](verification-photo.json). Il ne mesure ni la reconnaissance d’un équipement inconnu ni la justesse d’un diagnostic.

## Premier lot documentaire supplémentaire

Dix manuels ont été téléchargés et classés localement : cinq de pompes et cinq de compresseurs, soit 254 pages. Le [catalogue](../corpus/README.md) conserve les sources, versions, empreintes et pages de contrôle. Les droits d’utilisation restent à confirmer ; ces fichiers ne sont pas encore ajoutés aux autorisations applicatives ni aux index. Le [contrôle qualité](../corpus/controle-qualite.md) distingue détection automatique, examen visuel d’échantillons et validations non obtenues. Ce premier lot ne remplit pas encore l’objectif final de 30 à 50 documents autorisés.
