# Points à confirmer avec le professeur

Le choix d’architecture ne peut pas être confirmé à sa place. Ce document prépare la demande ; aucun message n’a été envoyé.

Message proposé :

> Bonjour Monsieur,
>
> Pour MaintiDoc, la première consigne mentionne PGVector avec un modèle d’embeddings open source, tandis que la feuille de route mentionne Qdrant et BGE-M3. Dois-je migrer vers Qdrant/BGE-M3 ou puis-je conserver PGVector pour le rendu ?
>
> Confirmez-vous que le corpus final doit contenir 30 à 50 documents autorisés couvrant deux familles d’équipements ? Je prépare un premier lot de cinq manuels de pompes et cinq manuels de compresseurs pour vérifier l’ingestion.
>
> Les manuels sont disponibles publiquement dans les bibliothèques des fabricants. Quelle preuve d’autorisation d’utilisation attendez-vous pour ce corpus pédagogique ? Je conserve les liens et les mentions de droits, sans republier les PDF sur GitHub.
>
> Merci.

## État des cinq actions

| Action | État |
| --- | --- |
| Confirmer architecture et volume avec le professeur | Questions préparées ; réponse du professeur attendue |
| Choisir deux familles | Pompes et compresseurs |
| Récupérer cinq manuels par famille | Vérifier les dix entrées et empreintes de `catalogue.json` |
| Classer les fichiers | `documents/pompes/` et `documents/compresseurs/` |
| Préparer la suite | Catalogue, contrôles PDF et procédure reproductible ; autorisation et indexation à effectuer ensuite |

Le premier lot ne couvre pas encore les 30 à 50 documents du corpus final. La disponibilité publique ne constitue pas une licence ouverte ni une preuve automatique d’autorisation d’entraînement ou de redistribution.

## Après confirmation

1. Compléter les autorisations d’utilisation et consigner les preuves.
2. Accorder les accès applicatifs nécessaires aux identifiants versionnés du catalogue.
3. Indexer uniquement les documents autorisés, avec la technologie confirmée.
4. Vérifier les réponses sur les pages de référence avant d’étendre le corpus.
5. Conserver séparément la validation humaine des annotations de fine-tuning.
