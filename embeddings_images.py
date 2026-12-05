import json
from pathlib import Path

import open_clip
import torch
from PIL import Image

dossier_images = Path("resultats/images")
fichiers = sorted(dossier_images.glob("page-*-image-*.png"))

if not fichiers:
    raise SystemExit("Aucune image trouvée. Lance d’abord extraction_pdf.py.")

modele, _, preparer_image = open_clip.create_model_and_transforms(
    "ViT-B-32",
    pretrained="laion2b_s34b_b79k",
)
modele.eval()

images_indexees = []

with torch.inference_mode():
    for fichier in fichiers:
        with Image.open(fichier) as image:
            pixels = preparer_image(image.convert("RGB")).unsqueeze(0)

        vecteur = modele.encode_image(pixels).float()
        vecteur = torch.nn.functional.normalize(vecteur, dim=1)

        images_indexees.append({
            "document": "attention-is-all-you-need.pdf",
            "page": int(fichier.name.split("-")[1]),
            "fichier": fichier.as_posix(),
            "embedding": vecteur[0].tolist(),
        })

sortie = Path("resultats/embeddings_images.json")
sortie.write_text(
    json.dumps(images_indexees, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(f"Images vectorisées : {len(images_indexees)}")
print(f"Dimensions d’un vecteur : {len(images_indexees[0]['embedding'])}")
print(f"Fichier créé : {sortie}")