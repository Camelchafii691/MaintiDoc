import json
from pathlib import Path

import ollama
from llama_index.readers.file import PyMuPDFReader

pdf = Path("documents/attention-is-all-you-need.pdf")
modele = "nomic-embed-text"
passages = []

# Découper le texte en passages de 180 mots avec 30 mots en commun.
pages = PyMuPDFReader().load_data(file_path=pdf)

for numero, page in enumerate(pages, start=1):
    if not any(caractere.isalpha() for caractere in page.text):
        continue

    mots = page.text.split()
    for debut in range(0, len(mots), 150):
        passages.append({
            "document": pdf.name,
            "page": numero,
            "type": "texte",
            "contenu": " ".join(mots[debut:debut + 180]),
        })
        if debut + 180 >= len(mots):
            break

# Garder chaque extrait de tableau dans un seul passage.
for fichier in sorted(Path("resultats/tableaux").glob("page-*.txt")):
    passages.append({
        "document": pdf.name,
        "page": int(fichier.stem.split("-")[1]),
        "type": "tableau",
        "contenu": fichier.read_text(encoding="utf-8"),
    })

# Demander les vecteurs à Ollama par lots de 16 passages.
for debut in range(0, len(passages), 16):
    lot = passages[debut:debut + 16]
    reponse = ollama.embed(
        model=modele,
        input=["search_document: " + passage["contenu"] for passage in lot],
    )
    for passage, vecteur in zip(lot, reponse.embeddings, strict=True):
        passage["embedding"] = vecteur

sortie = Path("resultats/embeddings.json")
sortie.write_text(
    json.dumps(passages, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(f"Passages vectorisés : {len(passages)}")
print(f"Dimensions d’un vecteur : {len(passages[0]['embedding'])}")
print(f"Fichier créé : {sortie}")