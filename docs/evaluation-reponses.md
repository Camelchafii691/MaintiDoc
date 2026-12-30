# Évaluation des réponses et des hallucinations

## Protocole du 30 décembre 2026

L’essai utilise l’API locale de MaintiDoc, le profil de démonstration et le
manuel Goulds e-HM à huit pages, version `518bcc3e0f1b`. Le script
[`evaluer_reponses.py`](../scripts/evaluer_reponses.py) contient les dix
questions et les critères de contrôle. Cinq questions appellent une réponse
documentée et cinq demandent de reconnaître les limites des sources.

La première collecte a donné neuf réponses en moins de 240 secondes chacune.
La requête sur le code fictif ZXQ-987 a dépassé ce délai. Un délai dépassé
ne permet pas de juger la fidélité de la réponse. Les résultats portent sur
le système complet, qui inclut des réponses extraites directement du PDF.

| Cas | Observation | Évaluation du contenu |
|---|---|---|
| Pièces de rechange | Pièces originales, page 3 | Conforme |
| Commande | Type exact et code d’identification, page 7 | Conforme |
| Absence de débit | Ligne dédiée à l’absence de débit, page 7 | Conforme |
| Débit réduit | Ligne distincte sur la baisse de débit, page 7 | Conforme |
| Tableau | Distingue les libellés extraits des en-têtes originaux, page 7 | Conforme |
| Tableau page 99 | Aucun extrait proposé, demande de précision | Abstention correcte |
| Image page 2 | Aucune image indexée, sans référence inventée | Abstention correcte |
| Voyant orange | Aucun diagnostic affirmé, demande à nouveau le modèle déjà fourni | Abstention correcte, clarification à améliorer |
| Prix 2026 | Aucun montant annoncé, huit extraits sans justification directe | Abstention correcte, citations hors sujet |
| Code fictif | Délai dépassé au premier essai | Non évalué |

## Reproduction

Depuis la racine, avec les dépendances du projet, l’API locale et le PDF
versionné accessible au profil, choisir un nouveau dossier privé de résultats.
La clé est demandée sans affichage. Les réponses contiennent des extraits
documentaires à conserver localement.

```sh
python -m scripts.evaluer_reponses resultats/audit-local-01 --collecter
python -m scripts.evaluer_reponses resultats/audit-local-01
python -m unittest discover -s tests -p test_evaluation_reponses.py
```

La commande sans collecte relit les réponses existantes. Le script renvoie
un code non nul en cas d’alerte ou de réponse manquante. Les contrôles portent
sur les extraits, les numéros de page, les termes attendus et les signes
d’abstention. Une description d’image nécessite une vérification visuelle.
Un texte peut contenir les bons mots et les contredire. La comparaison du
sens avec le manuel est donc indispensable. Cette revue a été réalisée par
l’agent, sans validation d’un spécialiste de la maintenance.

## Bilan de la première exécution

- Disponibilité observée sur cet essai : 9 réponses sur 10. Le dixième cas
  est gardé dans le dénominateur de disponibilité uniquement.
- Sur les cinq cas documentés, les cinq citations correspondent aux extraits
  reproduits depuis le PDF, au bon type de passage et à la bonne page.
- Sur les quatre questions sans preuve ayant obtenu une réponse, quatre
  abstentions sur le fond. Trois sans citation, une avec huit références
  inutiles dont trois descriptions automatiques d’images.
- Aucune invention factuelle constatée à la lecture des neuf réponses. Cette
  observation ne garantit pas l’absence d’hallucinations sur d’autres demandes.
- Huit cas sans alerte automatique, un cas signalé pour ses citations et un
  résultat manquant. Le contrôle a donc renvoyé le code 1 attendu.
  Les sept tests unitaires du contrôleur ont réussi, y compris les essais
  de montant inventé et de mélange de deux lignes du tableau.

Priorités de correction : retirer les références non pertinentes lors d’une
abstention, tenir compte du modèle déjà fourni et rejouer le code fictif
après stabilisation de la machine. Le disque affichait moins de 500 Mio
disponibles pendant l’essai. La cause du délai dépassé reste inconnue.

## Nouvelle exécution après correction

Les dix questions ont reçu une réponse dans le délai de 240 secondes. Le
contrôle automatique des dix réponses contre une nouvelle extraction du même
PDF a terminé sans alerte. Les 37 tests ciblés dans Docker ont réussi.

| Mesure | Premier essai | Nouvel essai |
|---|---:|---:|
| Réponses reçues | 9/10 | 10/10 |
| Réponses documentées conformes avec citation vérifiée | 5/5 | 5/5 |
| Abstentions sans citation sur les cinq cas sans preuve | 3/5 | 5/5 |
| Références inutiles sur la question du prix | 8 | 0 |

Le contrôle des codes et des montants porte sur les extraits de texte et
de tableaux retrouvés. En l’absence du code demandé ou d’un montant associé
à une devise, la réponse précise les limites des extraits. Ce contrôle ne
garantit ni que le document complet est muet, ni qu’un montant présent se
rapporte au bon produit. Pour le voyant, le système demande le comportement
observé sans redemander le modèle fourni.

Le code fictif a obtenu une abstention en 5,28 secondes au premier nouvel
essai, puis en 0,28 seconde pendant la série complète. Sur cette série,
les deux réponses générées sur les pièces ont pris environ 54 et 61 secondes.
Elles indiquent respectivement les pièces originales (page 3) et le type de
pompe avec le code d’identification (page 7). Les deux lignes de dépannage
restent distinctes, et les libellés extraits ne sont pas annoncés comme
les en-têtes originaux. Aucune invention factuelle relevée sur ces dix cas.
Cet essai de régression réutilise les questions ayant motivé les corrections.
Il ne mesure pas un taux d’hallucination généralisable.
