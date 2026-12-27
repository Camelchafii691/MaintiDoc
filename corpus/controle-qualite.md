# Contrôle du corpus

## Extension à 30 manuels

Le manifeste et le catalogue couvrent désormais 15 manuels de pompes et 15 manuels de compresseurs. Les 20 ajouts proviennent des bibliothèques officielles Xylem / Goulds Water Technology et California Air Tools.

- 30 empreintes SHA256 distinctes, 742 pages et 99 883 623 octets de PDF locaux.
- Texte exploitable, images ou tracés et tableaux détectés dans chaque manuel ; aucun besoin d’OCR signalé par le contrôle automatique.
- Modèles ou gammes, révisions, URL officielles et chemins locaux consignés dans [sources.json](sources.json) ; résultats détaillés dans [catalogue.json](catalogue.json).
- Le lien historique e-SV IM228R10 étant indisponible, la révision 11 de mai 2026 a été récupérée depuis la bibliothèque officielle Xylem.
- Le test du manifeste exige 30 identifiants, URL de téléchargement et chemins locaux distincts, avec 15 documents par famille.

Ces résultats sont des contrôles automatiques. L’examen visuel décrit ci-dessous concerne uniquement les dix documents du premier lot. Les droits et les limites de validation décrits plus bas restent applicables.

## Résultats observés du premier lot

- Dix PDF distincts : cinq manuels de pompes et cinq manuels de compresseurs.
- 254 pages au total, environ 28,5 Mo de fichiers locaux.
- Texte exploitable, visuels intégrés ou tracés vectoriels et tableaux détectés dans chacun.
- Chaque fichier possède une empreinte SHA256 et un identifiant versionné d’indexation.
- Les dix fichiers sont exclus de Git ; le dépôt contient leurs sources et métadonnées.
- 198 tests automatisés réussis, dont neuf contrôles du nouvel outil de préparation.

## Échantillons examinés à l’écran

Numérotation : pages du fichier PDF. L’examen porte sur la lisibilité et la présence des modalités, pas sur la validité de procédures de maintenance ou d’annotations de fine-tuning.

| Identifiant | Pages examinées | Observation |
| --- | --- | --- |
| goulds-3657-3757-im009r03 | 7 | Coupes techniques et nomenclature tabulaire |
| goulds-3656-3756-im010r11 | 12 | Vue éclatée et listes de composants |
| goulds-ics-icsf-im011r08 | 1, 8 | Identification du modèle, dessins dimensionnels et tableaux |
| goulds-shv-npv-im101r05 | 7 | Coupes NPV et tableau des pièces |
| goulds-vic-iomgwvicr01 | 24, 28 | Tableau de dépannage ; schéma et tableau dimensionnel |
| cat-2010a-2024-08 | 1, 13 | Photographie du modèle et tableau de dépannage |
| cat-4610ac-2024-08 | 1, 13 | Photographie du modèle et tableau de dépannage |
| cat-4620ac-2024-08 | 1, 7 | Photographie, vue éclatée et nomenclature tabulaire |
| cat-8010-2022-12 | 1, 13 | Photographie du modèle et tableau de dépannage |
| cat-10020c-2016-06 | 1, 13 | Photographie du modèle et tableau de dépannage |

## Limites et statut

La détection automatique de tracés peut compter un cadre ou un logo ; c’est pourquoi les pages ci-dessus ont été examinées visuellement. Cet examen d’échantillons ne garantit pas la qualité d’extraction de toutes les pages. Le lecteur actuel n’extrait pas nécessairement toutes les figures vectorielles comme des images autonomes.

Les versions des manuels California Air Tools proviennent des libellés de leur bibliothèque ; les empreintes fixent précisément les fichiers récupérés. Plusieurs tableaux de dépannage de ces modèles sont proches : il faudra éviter les fuites entre entraînement et évaluation, au-delà du simple découpage par fichier.

Le manuel ICS/ICS-F mentionne l’arrêt de la configuration ICS-F sur châssis ; une documentation publique n’est pas nécessairement la version appropriée pour chaque équipement.

Aucune réponse du professeur n’a été obtenue. Les droits d’utilisation restent à confirmer et aucune licence ouverte de redistribution n’a été établie. Le téléchargement ne vaut ni validation métier, ni autorisation d’entraînement. Les accès applicatifs et l’indexation n’ont pas été modifiés. La prochaine étape est décrite dans [validation-attendue.md](validation-attendue.md).
