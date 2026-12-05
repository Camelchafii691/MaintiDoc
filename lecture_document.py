import argparse
import re
from pathlib import Path

import pymupdf
from llama_index.readers.file import PyMuPDFReader

LEGENDE = re.compile(r"(?im)^\s*(?:figure|fig\.)\s*\d+\s*[:.]")


def lire_document(chemin):
    pages = PyMuPDFReader().load_data(file_path=chemin)
    passages = [
        {"page": numero, "type": "texte", "contenu": page.text.strip()}
        for numero, page in enumerate(pages, start=1)
        if any(caractere.isalpha() for caractere in page.text)
    ]
    images = []

    with pymupdf.open(chemin) as pdf:
        for numero, page in enumerate(pdf, start=1):
            for tableau in page.find_tables(strategy="lines_strict").tables:
                lignes = [
                    " | ".join((cellule or "").replace("\n", " ")
                               for cellule in ligne)
                    for ligne in tableau.extract()
                ]
                passages.append({
                    "page": numero,
                    "type": "tableau",
                    "contenu": "\n".join(lignes),
                })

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
    print(f"Tableaux détectés : {sum(p['type'] == 'tableau' for p in passages)}")
    print(f"Images extraites : {len(images)}")

    for image in images:
        print(f"{image['nom']} — {image['legende'] or 'Légende indisponible'}")