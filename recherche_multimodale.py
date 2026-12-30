"""Fusion réciproque des rangs : texte, descriptions et similarité CLIP."""
import re
from recherche import chercher_passages
from recherche_images import chercher_images
from reranker import reclasser_passages
from depannage import categorie_symptome, est_demande_depannage, lignes_correspondantes
from pertinence import est_sommaire, intitules_section, selectionner_section, numero_figure


def fusionner(listes, limite=10):
    candidats, scores = {}, {}
    for liste in listes:
        for rang, passage in enumerate(liste, 1):
            cle = tuple(passage[:4])
            candidats[cle] = passage
            scores[cle] = scores.get(cle, 0) + 1 / (60+rang)
    return [candidats[c] for c in sorted(scores, key=scores.get, reverse=True)[:limite]]


def rechercher(question, document, *, photo=None, limite=8):
    if est_demande_depannage(question):
        if categorie_symptome(question) is None:
            return []
        textes = chercher_passages(question, limite=40, document=document)
        # Ni prose de page ni autres symptômes ne sont transmis à la génération.
        return lignes_correspondantes(question, textes, document)[:limite]
    textes = chercher_passages(question, limite=20, document=document)
    intitules = intitules_section(question)
    numero = numero_figure(question)
    if numero:
        textes.extend(chercher_passages(f"Figure {numero}", limite=40, document=document))
    if intitules or numero:
        # Une requête ciblée retrouve la section même si la question complète
        # a privilégié des tableaux ou des paragraphes voisins.
        for titre in intitules[:1]:
            textes.extend(chercher_passages(titre, limite=20, document=document))
        textes = selectionner_section(question, [p for p in textes if p[0] == document])
    if not re.search(r"sommaire|table of contents|plan du document", question, re.IGNORECASE):
        # Un renvoi de sommaire n'est pas la section technique qu'il annonce.
        textes = [p for p in textes if not est_sommaire(p[3])]
    demande_tableau = re.search(
        r"\b(?:tableaux?|tables?)\b", question, re.IGNORECASE
    )
    demande_sommaire = re.search(
        r"sommaire|table of contents|plan du document",
        question,
        re.IGNORECASE,
    )

    if demande_tableau and not demande_sommaire:
        tableaux = [
            passage for passage in textes
            if passage[2] == "tableau"
        ]
        if not tableaux and not (numero or intitules):
            tableaux = [p for p in chercher_passages(
                question, limite=limite, document=document, tableaux=True
            ) if p[2] == "tableau"]
        uniques = list({
            tuple(passage[:4]): passage
            for passage in tableaux
        }.values())
        return reclasser_passages(question, uniques, limite=limite)
    if intitules or numero:
        # Les descriptions automatiques ne justifient pas une section technique.
        uniques = list({tuple(p[:4]): p for p in textes}.values())
        return reclasser_passages(question, uniques, limite=limite)
    descriptions = [(d, p, "image", texte, distance) for d, p, _, texte, distance
                    in chercher_images(texte=question, limite=5, document=document)]
    listes = [textes, descriptions]
    if photo is not None:
        listes.append([(d, p, "image", texte, distance) for d, p, _, texte, distance
                       in chercher_images(photo=photo, limite=5, document=document)])
    return reclasser_passages(question, fusionner(listes, limite=15), limite=limite)
