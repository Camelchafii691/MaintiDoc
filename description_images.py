import json
from pathlib import Path

import ollama

from configuration import modele_vision


def decrire_image(fichier):
    reponse = ollama.generate(
        model=modele_vision(),
        prompt="Describe this image.",
        images=[fichier.read_bytes()],
        options={"temperature": 0, "num_predict": 120},
    )
    description = (reponse.response or "").strip()
    if not description:
        raise ValueError(f"Description vide pour {fichier.name}")
    return description


if __name__ == "__main__":
    images = sorted(Path("resultats/images").glob("page-*-image-*.png"))
    if not images:
        raise SystemExit("Aucune image extraite dans resultats/images.")

    descriptions = {}
    for image in images:
        descriptions[image.name] = decrire_image(image)
        print(f"{image.name} : {descriptions[image.name]}", flush=True)

    sortie = Path("resultats/descriptions_images.json")
    sortie.write_text(
        json.dumps(descriptions, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nDescriptions générées : {len(descriptions)}")
    print(f"Fichier créé : {sortie}")