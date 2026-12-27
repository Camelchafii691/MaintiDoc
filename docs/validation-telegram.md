# Validation Telegram — état des essais

## Parcours réellement observés

Les essais manuels transmis par l'utilisateur dans Telegram confirment :

- `/start`, `/documents` et `/use` fonctionnent avec le compte autorisé.
- La question sur la section « Spare parts » renvoie les pièces originales,
  le manuel Goulds e-HM et la page PDF 3.
- `/history POMPE-01` et `/tickets POMPE-01` renvoient des données signalées
  comme simulées.
- Un brouillon reste `en_attente_validation`, sans approbateur ni ticket.
  Après `/approve`, il devient `cree` et le ticket de démonstration n° 4
  apparaît dans la liste.
- Un second brouillon devient `annule` après `/cancel`, avec `ticket_id: null`.
  La liste conserve quatre tickets : aucune création à l'annulation.

Les jetons, clés API et associations personnelles restent hors du dépôt.

## Régression observée sur une photo

Une photo d'imprimante accompagnée d'une demande d'identification a produit
des citations du manuel de pompe Goulds et une affirmation de bon état non
justifiée. Le transport de la photo fonctionnait, mais ce résultat ne validait
pas la réponse multimodale.

### Correction

`agent_maintenance.py` contrôle désormais l'identification explicitement
fournie dans la question originale avant de traiter une photo. Le choix du PDF
ne constitue pas une identification. Sans modèle correspondant au document,
la réponse demande le fabricant, le modèle ou une photo de la plaque
signalétique, sans citation, diagnostic ni action de ticket. L'observation VLM
et la similarité CLIP ne peuvent pas contourner ce contrôle.

Cette règle est volontairement prudente : elle s'applique aussi à une photo
qui ressemble au bon équipement, tant que l'utilisateur n'a pas confirmé son
modèle dans la question. Elle ne prétend pas reconnaître automatiquement les
marques ou vérifier l'identité physique d'une machine.

Si l'utilisateur indique un modèle correspondant au PDF, l'analyse VLM et la
recherche avec CLIP restent disponibles. Si cette recherche ne produit aucune
source, la génération documentaire est remplacée par une clarification. Les
consignes de génération interdisent aussi de déduire le bon fonctionnement
d'une machine à partir d'une photo.

Les contrôles d'accès sont vérifiés avant ces réponses de clarification.
Les nouveaux tests couvrent le cas de la capture, un modèle différent du PDF,
un modèle inconnu, une photo de dépannage, l'absence de passages et le retour
API avec une vraie image PNG de test. Le test existant des pièces de rechange
avec photo précise maintenant le modèle pour vérifier le parcours autorisé.

Vérification exécutée après correction :

```bash
.venv/bin/python -m pytest -q tests resultats/tests/test_evaluation_local.py
```

Résultat : **320 tests réussis**, avec 9 avertissements de dépendances.

Après démarrage de l'API corrigée, un appel authentifié réel à `/ask` avec
une image PNG de test et la question d'identification retourne HTTP 200,
une clarification, aucune citation et aucun brouillon. Cet appel vérifie
le traitement API indépendamment de l'affichage Telegram.

### Nouvel essai réel réussi

La capture transmise par l'utilisateur le 27 décembre 2026, avec une réponse
horodatée à 16:48, confirme le nouvel affichage dans Telegram. La même photo
d'imprimante envoyée avec sa question en légende reçoit une demande du
fabricant, du modèle ou de la plaque signalétique. La réponse ne cite aucune
page du manuel Goulds et n'affirme aucun état de fonctionnement. Le cas de
régression observé est donc validé dans la conversation réelle.

### Photo avec modèle précisé : essai réel réussi

La capture suivante, transmise le 27 décembre 2026, montre une image de
plusieurs pompes avec une légende précisant « pompe Goulds e-HM » et demandant
quelles pièces de rechange utiliser selon le manuel sélectionné. La réponse
horodatée à 16:55 indique les pièces originales pour les composants usés ou
défectueux et cite uniquement
`manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf`, page PDF 3.
Elle n'affirme aucun état de fonctionnement. Le parcours Telegram avec photo
et modèle fourni par l'utilisateur est validé pour cette question. Cet essai
ne démontre pas une reconnaissance autonome du modèle à partir des pixels,
puisque l'identification était explicitement fournie dans la légende.

## Brouillons terminés et contrôles d'accès

`bot_telegram.py` propose désormais `/approve` et `/cancel` uniquement lorsque
le statut est `en_attente_validation`. Un brouillon créé ou associé à un ticket
existant affiche le numéro du ticket, sans proposer de nouvelle décision.
Un brouillon annulé ne propose plus d'action. Les états non reconnus ou déjà
approuvés ne sont pas traités comme des brouillons en attente.

Le brouillon terminé est retiré de la mémoire d'approbation de la conversation.
La consultation d'un autre brouillon terminé ne supprime pas un brouillon
distinct toujours en attente. Une vérification supplémentaire bloque également
une approbation si un ancien état terminé subsiste dans cette mémoire ; les
autorisations et validations du backend continuent de s'appliquer.

Les tests des gestionnaires Telegram vérifient le refus d'un compte absent
de la liste autorisée pour `/start`, `/documents`, `/ask`, `/history`,
`/create_ticket` et `/approve`, avant tout appel API. Pour les photos, le refus
précède aussi le téléchargement. Les conversations de groupe restent refusées.
Ce sont des essais automatisés avec des messages simulés, pas des échanges
réels depuis un second compte Telegram.

La suite `tests` et les tests locaux d'évaluation du reranker ont été relancés
après cette correction : **338 tests réussis**, avec 9 avertissements de
dépendances. Le bot a été redémarré pour permettre le contrôle visuel réel.

Les réponses Telegram ensuite transmises par l'utilisateur confirment le rendu
réel : le brouillon créé affiche `Statut : cree` et `Ticket associé : 4`,
tandis que le brouillon annulé affiche `Statut : annule` et conserve
`ticket_id: null`. Aucun des deux messages ne propose `/approve` ou `/cancel`.
La correction de l'affichage des brouillons terminés est donc validée dans
Telegram en plus des contrôles automatisés.

## Essai réel d'un compte non autorisé

L'utilisateur confirme avoir effectué l'essai depuis un autre compte Telegram
et avoir reçu « Compte Telegram non autorisé. ». Ce résultat est consigné
d'après son retour explicite, sans capture conservée ni observation directe
par l'agent. Il complète les contrôles automatisés des gestionnaires décrits
ci-dessus. Le retour ne détaille pas chaque commande testée ; il ne constitue
donc pas une vérification manuelle de toutes les commandes depuis ce compte.

Les parcours Telegram prévus dans cette validation ont été exercés : réponse
documentaire sourcée, deux cas photo, historique simulé, préparation,
approbation et annulation de ticket, affichage des brouillons terminés et
refus d'un compte non autorisé. Ces résultats portent sur les cas et preuves
décrits dans ce rapport ; ils ne garantissent pas tous les usages en production.
Aucun entraînement ou déploiement distant n'est associé à cette correction.
