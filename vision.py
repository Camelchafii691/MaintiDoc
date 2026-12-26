from io import BytesIO

import ollama
from PIL import Image, UnidentifiedImageError

from configuration import modele_vision

MAX_PHOTO = 8 * 1024 * 1024


def valider_photo(donnees):
    if not donnees or len(donnees) > MAX_PHOTO:
        raise ValueError("Photo vide ou supérieure à 8 Mo.")
    try:
        with Image.open(BytesIO(donnees)) as image:
            if image.format not in ("JPEG", "PNG") or image.width*image.height > 20_000_000:
                raise ValueError("Image PNG/JPEG de 20 mégapixels maximum attendue.")
            image.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as erreur:
        raise ValueError("Photo PNG/JPEG invalide.") from erreur
    return donnees


def analyser_photo(donnees):
    valider_photo(donnees)
    # Moondream répond mieux à sa consigne courte standard. L'observation reste
    # explicitement non vérifiée et non fiable dans le contexte de l'agent.
    resultat = ollama.generate(model=modele_vision(), images=[donnees],
        prompt="Describe this image.", options={"temperature": 0, "num_predict": 120})
    description = (resultat.response or "").strip()
    if not description:
        raise ValueError("Le modèle visuel n’a pas produit de description. Réessaie avec une photo plus lisible.")
    return description
