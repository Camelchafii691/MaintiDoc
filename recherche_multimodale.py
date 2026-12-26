"""Fusion réciproque des rangs : texte, descriptions et similarité CLIP."""
from recherche import chercher_passages
from recherche_images import chercher_images
from reranker import reclasser_passages


def fusionner(listes, limite=10):
    candidats, scores = {}, {}
    for liste in listes:
        for rang, passage in enumerate(liste, 1):
            cle = tuple(passage[:4])
            candidats[cle] = passage
            scores[cle] = scores.get(cle, 0) + 1 / (60+rang)
    return [candidats[c] for c in sorted(scores, key=scores.get, reverse=True)[:limite]]


def rechercher(question, document, *, photo=None, limite=8):
    textes = chercher_passages(question, limite=10, document=document)
    descriptions = [(d, p, "image", texte, distance) for d, p, _, texte, distance
                    in chercher_images(texte=question, limite=5, document=document)]
    listes = [textes, descriptions]
    if photo is not None:
        listes.append([(d, p, "image", texte, distance) for d, p, _, texte, distance
                       in chercher_images(photo=photo, limite=5, document=document)])
    return reclasser_passages(question, fusionner(listes, limite=15), limite=limite)
