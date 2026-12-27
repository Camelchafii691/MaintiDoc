import argparse
import re
from pathlib import Path

import pymupdf
from llama_index.readers.file import PyMuPDFReader

LEGENDE = re.compile(r"(?im)^\s*(?:figure|fig\.)\s*\d+\s*[:.]")


def nettoyer_cellule(texte):
    texte = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", texte or "")
    return " ".join(texte.split())


def formater_ligne(symptome, solutions, document, page):
    return (f"Symptôme : {symptome}\nCauses et solutions : {solutions}\n"
            f"Document : {document}\nPage PDF : {page}")


def extraire_lignes(tableau, document, page, *, identifiant_tableau=0, contexte=""):
    lignes = tableau.extract()
    if not lignes:
        return []
    # Certaines grilles produisent une colonne entièrement vide ; elle n'a
    # aucune valeur à associer à un symptôme et peut être retirée sans inférence.
    colonnes = [i for i in range(max(map(len, lignes)))
                if any(i < len(ligne) and nettoyer_cellule(ligne[i]) for ligne in lignes)]
    lignes = [[ligne[i] if i < len(ligne) else None for i in colonnes] for ligne in lignes]
    entete = [nettoyer_cellule(c).lower() for c in lignes[0]]
    depannage = (len(entete) == 2 and entete[0] in {"problem", "symptom", "symptôme", "problème"}
                 and ("cause" in entete[1] or "solution" in entete[1]))
    if not depannage:
        # Les colonnes, sous-en-têtes et cellules fusionnées des tableaux
        # généraux se comprennent ensemble ; ne jamais en isoler une ligne.
        contenu = []
        if contexte:
            contenu.append(f"Contexte : {contexte}")
        header = getattr(tableau, "header", None)
        if header is not None and header.external:
            contenu.append("En-têtes externes : " + " | ".join(nettoyer_cellule(c) for c in header.names))
        contenu.extend(" | ".join(nettoyer_cellule(c) for c in ligne) for ligne in lignes if any(ligne))
        if not contenu:
            return []
        contenu.extend([f"Document : {document}", f"Page PDF : {page}"])
        return [{"page": page, "type": "tableau", "document": document,
                 "tableau": identifiant_tableau, "contenu": "\n".join(contenu)}]
    passages = []
    for ligne in lignes[1:] if depannage else lignes:
        cellules = [nettoyer_cellule(c) for c in ligne]
        if not any(cellules):
            continue
        passage = {"page": page, "type": "tableau", "document": document, "tableau": identifiant_tableau}
        if depannage:
            # Une cellule fusionnée ou vide n'autorise pas à deviner son symptôme.
            if len(cellules) != 2 or not all(cellules):
                continue
            passage.update(symptome=cellules[0], solutions=cellules[1])
            passage["contenu"] = formater_ligne(*cellules, document, page)
        else:
            passage["contenu"] = (" | ".join(cellules)
                                  + f"\nDocument : {document}\nPage PDF : {page}")
        passages.append(passage)
    return passages


def contexte_tableau(page, tableau, tableaux):
    rectangle = pymupdf.Rect(tableau.bbox)
    precedents = []
    for x0, y0, x1, y1, texte, _, nature in page.get_text("blocks"):
        if nature != 0 or not texte.strip() or y1 > rectangle.y0 + 1:
            continue
        if min(x1, rectangle.x1) <= max(x0, rectangle.x0):
            continue
        centre = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
        if any(centre in pymupdf.Rect(t.bbox) for t in tableaux):
            continue
        precedents.append((y1, nettoyer_cellule(texte)))
    return "\n".join(texte for _, texte in sorted(precedents)[-2:])


def texte_hors_tableaux(page, tableaux):
    """Ne pas réinjecter les lignes des tableaux dans les passages de prose."""
    rectangles = [pymupdf.Rect(t.bbox) for t in tableaux]
    lignes = {}
    for x0, y0, x1, y1, mot, bloc, ligne, _ in page.get_text("words"):
        centre = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
        if not any(centre in rectangle for rectangle in rectangles):
            lignes.setdefault((bloc, ligne), []).append(mot)
    return "\n".join(" ".join(mots) for mots in lignes.values()).strip()


def lire_document(chemin):
    pages = PyMuPDFReader().load_data(file_path=chemin)
    passages = []
    images = []

    with pymupdf.open(chemin) as pdf:
        for numero, page in enumerate(pdf, start=1):
            tableaux = page.find_tables(strategy="lines_strict").tables
            texte = texte_hors_tableaux(page, tableaux) if tableaux else pages[numero - 1].text.strip()
            if any(c.isalpha() for c in texte):
                passages.append({"page": numero, "type": "texte", "contenu": texte})
            for indice, tableau in enumerate(tableaux, start=1):
                passages.extend(extraire_lignes(tableau, Path(chemin).name, numero,
                    identifiant_tableau=indice, contexte=contexte_tableau(page, tableau, tableaux)))

            legendes = []
            for bloc in page.get_text("blocks"):
                match = LEGENDE.search(bloc[4]) if bloc[6] == 0 else None
                if match:
                    legendes.append(" ".join(bloc[4][match.start():].split()))

            # On associe une légende de page seulement si elle est unique.
            legende = legendes[0] if len(legendes) == 1 else ""
            references = dict.fromkeys(image[0] for image in page.get_images())

            for reference in references:
                image = pdf.extract_image(reference)
                if image:
                    images.append({
                        "page": numero,
                        "nom": f"page-{numero:02d}-image-{reference}.{image['ext']}",
                        "donnees": image["image"],
                        "legende": legende,
                    })

    return len(pages), passages, images


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", type=Path)
    args = parser.parse_args()

    pages, passages, images = lire_document(args.pdf)
    print(f"Pages lues : {pages}")
    print(f"Passages de tableaux extraits : {sum(p['type'] == 'tableau' for p in passages)}")
    print(f"Images extraites : {len(images)}")

    for image in images:
        print(f"{image['nom']} — {image['legende'] or 'Légende indisponible'}")
