from pathlib import Path
import pymupdf

from llama_index.readers.file import PyMuPDFReader

chemin_pdf = Path("documents/attention-is-all-you-need.pdf")

lecteur = PyMuPDFReader()
pages = lecteur.load_data(file_path=chemin_pdf)

print(f"Nombre de pages lues : {len(pages)}")

for numero, page in enumerate(pages, start=1):
    texte = page.text.strip()
    print(f"Page {numero} — {len(texte)} caractères")

print("\nAperçu de la page 1 :")
print(pages[0].text[:500])
dossier_images = Path("resultats/images")
dossier_tableaux = Path("resultats/tableaux")
dossier_images.mkdir(parents=True, exist_ok=True)
dossier_tableaux.mkdir(parents=True, exist_ok=True)

# Chaque rectangle correspond à une zone de tableau dans ton PDF.
zones_tableaux = {
    7: (110, 112, 501, 163),
    9: (125, 275, 490, 414),
    10: (110, 409, 598, 652),
    11: (110, 65, 500, 147),
}

nombre_images = 0
nombre_extraits = 0

with pymupdf.open(chemin_pdf) as pdf:
    for numero, page in enumerate(pdf, start=1):
        references = dict.fromkeys(image[0] for image in page.get_images())

        for reference in references:
            image = pdf.extract_image(reference)
            if image:
                nom = f"page-{numero:02d}-image-{reference}.{image['ext']}"
                (dossier_images / nom).write_bytes(image["image"])
                nombre_images += 1

        if numero in zones_tableaux:
            zone = pymupdf.Rect(zones_tableaux[numero])
            texte = page.get_text("text", clip=zone, sort=True).strip()
            fichier = dossier_tableaux / f"page-{numero:02d}.txt"
            fichier.write_text(texte, encoding="utf-8")
            nombre_extraits += 1

print(f"\nImages extraites : {nombre_images}")
print(f"Extraits de tableaux : {nombre_extraits}")