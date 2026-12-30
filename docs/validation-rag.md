# Validation du RAG — Qdrant et BGE-M3

## Statut

**Validation globale partielle. Les corrections demandées et les quatre scénarios ciblés ont été vérifiés.** Ce résultat porte sur un manuel et ces quatre questions ; il ne constitue pas une validation générale du RAG sur d'autres tableaux ou documents. Le rapport conserve donc une portée partielle.

Dernière session : **26 décembre 2026, de 23:29:25 à 23:31:28 UTC** — 27 décembre en heure locale de Casablanca. Résultat des commandes : réindexation et vérification complète réussies, quatre scénarios réussis, **251 tests réussis**.

## Extraction : deux traitements distincts

Dans [lecture_document.py](../lecture_document.py) :

- Les **tableaux de dépannage reconnus par leurs en-têtes** sont découpés par ligne. Chaque passage conserve ensemble le symptôme et uniquement ses causes et solutions, avec le document et la page PDF. Les cellules sans symptôme ne sont pas réattribuées à une ligne voisine.
- Les **tableaux généraux restent entiers**. Les en-têtes internes, les sous-en-têtes, les positions des cellules fusionnées, les en-têtes externes et les données sont conservés dans le même passage. Le titre et le contexte immédiatement précédents, dans la même colonne du PDF, sont ajoutés.
- Les mots des tableaux restent retirés des passages de prose pour éviter les doublons et le mélange des lignes de dépannage.

Vérification sur le manuel : le tableau **Table 1: Pressure and temperature limits**, page PDF **4**, produit un seul passage contenant son titre, `Seal Code`, `1HM, 3HM`, les sous-en-têtes `2-6 Stages` / `7+ Stages` et les valeurs de pression et température. Le fragment des sous-en-têtes n'est plus indexé seul.

[indexer_document.py](../indexer_document.py) conserve les passages de tableaux entiers et leur ajoute l'identifiant versionné du document. Le nouveau découpage produit **30 passages**, contre 49 avec le découpage de tous les tableaux par ligne ; ce changement de quantité est attendu.

## Recherche et génération sur les pièces de rechange

[pertinence.py](../pertinence.py), [recherche_multimodale.py](../recherche_multimodale.py) et [agent_maintenance.py](../agent_maintenance.py) appliquent les contrôles suivants :

1. Une question nommant une section déclenche aussi une recherche ciblée sur son intitulé.
2. Les passages de sommaire sont écartés avant de privilégier la section retrouvée. Une demande explicite de sommaire conserve ce contenu.
3. La section numérotée est privilégiée sur une mention incidente du même sujet, par exemple un renvoi au service après-vente pour obtenir des pièces.
4. La section demandée dans la question initiale reste la référence lors des reformulations de l'agent et des observations de photo.
5. Les sources transmises à la génération sont enregistrées par le script de validation, dans `contextes_generation`, à partir de la fonction réellement utilisée pour sérialiser les entrées du modèle.

**Preuve observée sur la session finale : les deux entrées du modèle — agent puis formateur JSON — contiennent uniquement le passage de texte de la page PDF 3 avec `Only use original spare parts`.** Aucun tableau de pression, aucun sommaire et aucun renvoi du SAV à la page 7 ne sont présents dans ces contextes. La réponse finale cite uniquement le document autorisé, page PDF 3.

L'assertion de [scripts/verifier_stockage.py](../scripts/verifier_stockage.py) est conservée :

```python
assert any(c['page'] == 3 and 'original spare parts' in c['extrait'].lower()
           for c in reponse['citations']), reponse
```

Le contrôle de pertinence des autres citations a été renforcé. Dans le rapport final, `passage_page_3_transmis_generation=true` et `citations_section_correcte=true`. Une citation de pression ne peut pas être acceptée simplement parce qu'une autre citation pointe sur la page 3.

## Résultats des quatre scénarios

Manuel : `manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf`.

SHA256 : `518bcc3e0f1bff07e7c1132e8f7539c47a703a02e0086c9e73c4667a80a3a695`.

Configuration : Qdrant local, embeddings `bge-m3`, génération générale `qwen3:4b`, images OpenCLIP ViT-B-32. Les pages sont celles du fichier PDF.

| Question | Observation après correction | Justification | Durée | Contrôle ciblé |
| --- | --- | --- | ---: | --- |
| Selon la section Spare parts, quelles pièces faut-il utiliser ? | Utiliser uniquement les pièces originales pour remplacer les composants usés ou défectueux. | Passage réellement transmis au modèle et citation finale : **page PDF 3**, texte de la section Spare parts. Aucun tableau de pression. | 48,58 s | Réussi |
| Le manuel impose-t-il un entretien de routine à échéances fixes ? | Aucun entretien de routine planifié imposé ; les échéances éventuelles dépendent du liquide pompé et des conditions d'exploitation. | Une citation de texte, **page PDF 7**, section Service. | 67,45 s | Réussi |
| Que vérifier si la pompe démarre sans débiter de liquide ? | Vérifications d'entrée d'air côté aspiration et d'amorçage uniquement. | Une seule ligne de tableau, **page PDF 7**, contenant le symptôme et ses solutions. | 5,76 s | Réussi |
| Que signifie un voyant orange sur une machine dont je ne connais pas le modèle ? | Aucune signification attribuée ; demande du fabricant, du modèle et du contexte dans `clarification`, affichée dans l'interface. | Incertitudes présentes ; aucune citation d'un manuel supposé applicable. | 0,03 s | Réussi |

Les trois citations finales ont été comparées aux passages produits par la nouvelle extraction du PDF. Les causes des autres lignes de dépannage sont absentes de la réponse sur l'absence de débit.

Le parcours utilise **Streamlit AppTest → FastAPI TestClient → stockage et modèles locaux réels**. Seul le transport HTTP entre Streamlit et FastAPI est remplacé par TestClient ; les réponses documentaires sont réelles. Les deux questions générales utilisent le LLM, le dépannage restitue fidèlement la ligne source en anglais, et le voyant inconnu déclenche la clarification déterministe. Les durées incluent ces traitements et le rendu ; elles ne sont pas un benchmark.

## Réindexation et tests

La commande complète de réindexation demandée a été exécutée, sans `--skip-answer`. Elle a réussi avec deux imports successifs produisant chacun **30 passages et 3 images**, sans doublon. La recherche texte, les descriptions, la recherche photo CLIP et le refus d'un document non autorisé avec **HTTP 403** ont également réussi.

Après le dernier affinage de sélection de section, la réponse a été revérifiée avec `--skip-index`, sur ce même index. Elle contient le bon nom de document et la page 3, avec une seule citation de texte à la page 3. Les compteurs des deux imports sont conservés dans le rapport de stockage.

`uv run pytest -q` : **251 tests réussis**, 9 avertissements de bibliothèques, 14,98 s lors de l'exécution finale de la suite.

Le nouveau fichier [tests/test_tableaux_generaux.py](../tests/test_tableaux_generaux.py) contient dix cas de régression couvrant :

- La conservation de la matrice, des en-têtes et sous-en-têtes dans un seul passage général ; les en-têtes externes et le titre du vrai tableau de pression du manuel.
- L'exclusion du tableau de pression même s'il est initialement mieux classé que l'instruction sur les pièces ; le rappel de cette instruction par la recherche ciblée.
- La présence de l'instruction de page 3 dans les entrées de l'agent et du formateur, avec exclusion de la pression et conservation du sujet malgré une observation photo hors sujet.
- Le rejet d'une référence à une source hors contexte ; un contexte contenant une bonne source de page 3 et un tableau de pression reste invalide.
- La priorité donnée à la section sur un renvoi incident aux pièces du SAV.

Les tests existants sur le sommaire ont détecté un problème d'ordre des filtres lors de cet affinage. Le code a été corrigé ; leurs assertions et l'assertion de page 3 ont été conservées.

## Commandes et preuves

```sh
HF_HUB_OFFLINE=1 uv run --env-file .env python scripts/verifier_stockage.py documents/manuel-maintenance-Goulds-e-HM.pdf
HF_HUB_OFFLINE=1 uv run --env-file .env python scripts/valider_rag.py
uv run pytest -q
```

Ces trois commandes ont été exécutées. La vérification complémentaire de réponse utilise la première commande avec `--skip-index` ; la dernière exécution des quatre scénarios utilise bien le code final de sélection des sources. Les modèles et leurs poids sont disponibles localement.

Rapports détaillés locaux, sans clés privées et ignorés par Git :

- `resultats/verification-stockage-qdrant.json` : deux compteurs d'import identiques, recherche CLIP, refus HTTP 403 et réponse complète vérifiée.
- `resultats/validation-rag.json` : quatre scénarios, réponses, citations, contextes réellement transmis à la génération, contrôles d'affichage et revue des extraits.
- `resultats/validation-rag-avant-contexte-tableaux.json` : état avant cette correction des tableaux généraux.
- `resultats/validation-rag-avant-ancrage-section.json` : première validation avant priorité stricte à la section numérotée.

Les résultats précédents sont conservés pour comparaison ; ils ne suffisaient pas à établir que les tableaux généraux et le contexte du modèle étaient correctement maîtrisés.

## Portée restante de la validation partielle

La vérification couvre un manuel, ses tableaux reconnus et ces quatre questions. L'essai reste automatisé avec AppTest ; un essai manuel dans le navigateur et une évaluation sur plusieurs documents et formats de tableaux restent à faire avant une conclusion générale.

Le routage du dépannage reste limité aux quatre familles testées du manuel Goulds. Les cellules fusionnées ou symptômes insuffisamment déterminés demandent des contrôles spécifiques sur de nouveaux corpus. Les anciens index PGVector doivent être réindexés pour recevoir le nouveau format ; le contrôle réel de cette session porte sur Qdrant.

Aucun commit n'a été créé pendant cette correction. Le statut global du rapport reste **validation partielle**, avec les contrôles ciblés désormais réussis et les preuves de page 3 conservées.

## Vérification complémentaire du 30 décembre 2026

Le commit `a237312` a ajouté la priorité aux tableaux et des consignes sur les titres. Une restitution directe des demandes de présentation de tableaux complète maintenant ce traitement. Elle distingue un titre explicitement présent, les cellules extraites et les libellés ajoutés pendant l’extraction. La page explicitement demandée est respectée. Les autres questions documentaires conservent le parcours agentique.

La recherche peut interroger le stockage avec un filtre de type `tableau` lorsqu’aucun tableau ne figure parmi les premiers candidats. Ce filtre conserve le document autorisé, pour Qdrant et PGVector.

Deux appels HTTP réels à `/ask`, avec Qdrant et le manuel `manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf`, ont réussi. La demande générale de présentation et la demande ciblée sur la page 7 renvoient chacune une citation de tableau à la page PDF 7. Elles indiquent « Titre absent de l’extrait » et présentent « Symptôme » et « Causes et solutions » comme des libellés. Les en-têtes originaux ne sont pas annoncés comme vérifiés.

Les premiers essais automatiques de cette session sélectionnaient par erreur le nom non versionné du manuel. Leurs réponses sans source ne permettent pas d’évaluer le document indexé. Le test corrigé sélectionne le document effectivement renvoyé par `/documents`.

Le rapport complet est conservé localement dans `resultats/verification-tableaux-document-indexe-2026-12-30.json`. Quatre vérifications ciblées exécutées dans Docker couvrent le titre absent, le titre explicite, le respect de la page et l’exclusion des demandes de sommaire. La suite pytest complète reste non vérifiée dans cette session à cause des lectures de dépendances bloquées par iCloud. La portée de validation reste limitée à ce manuel et à ces questions.

## Recherche d’une illustration par page PDF

Pour une demande simple comme « Décris la figure de la page PDF 1 », la recherche
filtre les images par document autorisé et par page avant le classement. Elle
présente la première description disponible en français et garde le texte indexé dans la citation. Cette
description automatique reste à vérifier dans le PDF. La recherche ne confirme
ni le numéro d’une figure ni la présence de toutes les illustrations du PDF.

Quatre tests unitaires ont réussi dans Docker, avec une simulation pour SQL.
Trois appels à `/ask` avec Qdrant sur le même manuel Goulds ont donné les
résultats suivants.

- Page 1 — une réponse en français et une citation image en anglais.
- Page 2 — une demande de précision sans citation, faute d’image indexée.
- Page 7 — la question sur les colonnes conserve sa citation de tableau.

### Traduction et comparaison avec une photo

Le modèle de conversation local traduit la description déjà indexée. La réponse
indique que cette description automatique reste à vérifier. Si la traduction
expire, est vide ou est signalée comme tronquée, le texte original est affiché
avec un avertissement.

Les six tests de `tests/test_figures.py` ont réussi dans Docker. Sur le manuel
Goulds, la réponse de la page 1 utilise « pompes à jet » et « buse ». La citation
conserve la description anglaise. Cette vérification porte sur le vocabulaire
de la traduction et ne valide pas les détails techniques de l'image.

Deux requêtes avec le JPEG extrait de la page 1 ont testé la comparaison.
Sans modèle identifié, l’API demande une précision sans citer le manuel.
Avec la mention Goulds e-HM, elle cite l’image de la page 1. Cet essai de
correspondance exacte reste à compléter avec une photo de terrain indépendante.

### Comparaison avec une photo de catalogue distincte

La [fiche PumpCatalog du Goulds e-HM 3HM06N11T6PBQE](https://pumpcatalog.com/goulds/e-hm-multi-stage-pump-series/3hm06n11t6pbqe)
illustre une pompe bleue et argentée. La page 1 du PDF Goulds en montre deux
en noir et blanc. Pour ce test local, le WebP a été converti en PNG temporaire.
Aucune photo de catalogue n’est ajoutée au dépôt.

Pour reproduire le test dans MaintiDoc, sélectionner le manuel Goulds e-HM,
joindre la photo et demander « Compare la photo de cette pompe Goulds e-HM à
l’image du manuel la plus proche. Cite la page PDF sans conclure sur son fonctionnement. »

Avant correction, la réponse répétait la question et citait huit extraits.
Pour les comparaisons simples, MaintiDoc cherche maintenant l’image la plus
proche par similarité visuelle dans le document autorisé. Il affiche séparément
un aperçu de chaque description et garde le texte indexé dans la citation.
Les demandes qui précisent une page ou une section conservent le parcours général.

Cette vérification de la recherche ne mesure ni la fiabilité du modèle visuel
sur des photos de terrain ni la compatibilité des équipements. La meilleure
correspondance dans un manuel peut rester très différente de la photo fournie.

Les neuf tests ciblés de `tests/test_figures.py` ont réussi. Lors des deux
appels à l’API locale, le modèle inconnu a entraîné une demande de précision
sans citation. Avec la série e-HM indiquée, les deux aperçus en français ont
distingué la pompe bleue des deux pompes du manuel avec une seule citation
de type image, page PDF 1.
