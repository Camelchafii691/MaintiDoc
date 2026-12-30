"""Mesurer le rang des pages annotées sur les manuels pilotes, sans écrire dans l’index."""
import argparse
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


# Empreintes du pilote VIC, distinct du classement sur candidats présélectionnés.
VIC_PDF = "480ae6a59faff46c6ab53be92fc80ae900c834bcb160d0a9ab3de79f72fe2e77"
VIC_LOT = "d9756b745813a504946a0948963360f950fbd456fd28f512131989d110d8b4f1"


def lire_lot(fichier, empreinte, *, test_final=False):
    if test_final:
        if fichier.stem != "test" or empreinte != VIC_PDF:
            raise ValueError("Le test final exige le manuel VIC du pilote")
    elif fichier.stem not in ("train", "validation"):
        raise ValueError("Le lot de test exige --test-final")
    contenu = fichier.read_bytes()
    if test_final and hashlib.sha256(contenu).hexdigest() != VIC_LOT:
        raise ValueError("Empreinte du lot VIC incorrecte")
    lignes = [json.loads(ligne) for ligne in contenu.splitlines() if ligne.strip()]
    if not lignes:
        raise ValueError("Lot pilote vide")
    return lignes


def evaluer(pdf, fichier, *, test_final=False):
    from indexer_document import preparer_extraits
    from lecture_document import lire_document
    from vectorisation import encoder_textes
    from pertinence import enrichir_requete

    empreinte = hashlib.sha256(pdf.read_bytes()).hexdigest()
    questions = lire_lot(fichier, empreinte, test_final=test_final)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-final", action="store_true", help="Évaluer uniquement le lot VIC figé")
    args = parser.parse_args()
    lots = [("train", "documents/manuel-maintenance-Goulds-e-HM.pdf"),
                        ("validation", "documents/compresseurs/california-air-tools-2010a-2024-08.pdf")]
    if args.test_final:
        lots = [("test", "documents/pompes/goulds-vic-iomgwvicr01.pdf")]
    for lot, chemin in lots:
        resultat = evaluer(Path(chemin), dossier / f"{lot}.jsonl", test_final=args.test_final)
        print(json.dumps(dict(modele=modele_embedding(), **resultat)), flush=True)
