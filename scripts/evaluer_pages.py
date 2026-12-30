"""Mesurer le rang des pages annotées sur deux manuels, sans écrire dans l’index."""
import hashlib
import json
import math
from pathlib import Path


def classer_pages(extraits, vecteurs, question, *, requete=None):
    """Meilleur cosinus par page, puis numéro de page pour départager les ex æquo."""
    passages = []
    for (page, nature, contenu), vecteur in zip(extraits, vecteurs, strict=True):
        produit = math.fsum(a * b for a, b in zip(question, vecteur, strict=True))
        score = produit / (math.hypot(*question) * math.hypot(*vecteur))
        if not math.isfinite(score):
            raise ValueError("Score non fini")
        passages.append(("", page, nature, contenu, 1 - score))
    passages.sort(key=lambda p: (p[4], p[1]))
    if requete is not None:
        from pertinence import prioriser_termes
        passages = prioriser_termes(requete, passages[:20]) + passages[20:]
    return list(dict.fromkeys(p[1] for p in passages))


def evaluer(pdf, fichier):
    from indexer_document import preparer_extraits
    from lecture_document import lire_document
    from vectorisation import encoder_textes
    from pertinence import enrichir_requete

    questions = [json.loads(ligne) for ligne in fichier.read_text().splitlines() if ligne.strip()]
    empreinte = hashlib.sha256(pdf.read_bytes()).hexdigest()
    if not questions or fichier.stem not in ("train", "validation"):
        raise ValueError("Lot pilote absent ou non autorisé")
    for q in questions:
        if q["split"] != fichier.stem or q["verified"] is not True or not q["verification"]["approved"]:
            raise ValueError("Annotation non vérifiée")
        if any(c["source_sha256"] != empreinte or c["document"] != pdf.name for c in q["candidates"]):
            raise ValueError("Le PDF ne correspond pas aux annotations")
    total, passages, _ = lire_document(pdf)
    extraits = preparer_extraits(passages, f"{pdf.stem}-{empreinte[:12]}.pdf")
    vecteurs = encoder_textes([texte for _, _, texte in extraits])
    requetes = encoder_textes([q["query"] for q in questions], requete=True)
    variantes = {q["query"]: enrichir_requete(q["query"]) for q in questions}
    modifiees = [q for q, variante in variantes.items() if q != variante]
    ajouts = dict(zip(modifiees, encoder_textes([variantes[q] for q in modifiees], requete=True),
                      strict=True)) if modifiees else {}
    details = []
    for q, vecteur in zip(questions, requetes, strict=True):
        cible, = [c for c in q["candidates"] if c["relevance"] == 1]
        page = cible["page"]
        if not 1 <= page <= total:
            raise ValueError("Page de référence invalide")
        avant = classer_pages(extraits, vecteurs, vecteur)
        pages = classer_pages(extraits, vecteurs, ajouts.get(q["query"], vecteur), requete=q["query"])
        rang = pages.index(page) + 1 if page in pages else None
        details.append(dict(id=q["id"], type=cible["type"], page=page, rang=rang, premiers=pages[:3],
                            rang_avant=avant.index(page) + 1 if page in avant else None))
    return dict(document=pdf.name, sha256=empreinte, lot=fichier.stem, pages=total,
                extraits=len(extraits), questions=len(details),
                top1_avant=sum(d["rang_avant"] == 1 for d in details),
                top3_avant=sum(0 < (d["rang_avant"] or 0) <= 3 for d in details),
                top1=sum(d["rang"] == 1 for d in details),
                top3=sum(d["page"] in d["premiers"] for d in details), details=details)


if __name__ == "__main__":
    from configuration import modele_embedding
    dossier = Path("resultats/datasets/reranker-v1")
    for lot, chemin in [("train", "documents/manuel-maintenance-Goulds-e-HM.pdf"),
                        ("validation", "documents/compresseurs/california-air-tools-2010a-2024-08.pdf")]:
        resultat = evaluer(Path(chemin), dossier / f"{lot}.jsonl")
        print(json.dumps(dict(modele=modele_embedding(), **resultat)), flush=True)
