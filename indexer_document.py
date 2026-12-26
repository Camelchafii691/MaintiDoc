import hashlib
import json
from pathlib import Path

import ollama
import psycopg

from description_images import decrire_image
from lecture_document import lire_document
from recherche_images import URL, encoder_photo
from configuration import chemin_donnees


def decouper(contenu):
    mots = contenu.split()
    if len(mots) <= 180:
        if mots:
            yield contenu.strip()
        return

    for debut in range(0, len(mots), 150):
        yield " ".join(mots[debut:debut + 180])
        if debut + 180 >= len(mots):
            break


def vectoriser_textes(textes):
    vecteurs = []
    for debut in range(0, len(textes), 16):
        lot = textes[debut:debut + 16]
        reponse = ollama.embed(
            model="nomic-embed-text",
            input=[f"search_document: {texte}" for texte in lot],
        )
        vecteurs.extend(json.dumps(vecteur) for vecteur in reponse.embeddings)
    return vecteurs


def indexer_document(chemin, nom_original):
    empreinte = hashlib.sha256(chemin.read_bytes()).hexdigest()
    document = f"{Path(nom_original).stem}-{empreinte[:12]}.pdf"
    pages, passages, images = lire_document(chemin)

    extraits = [
        (passage["page"], passage["type"], texte)
        for passage in passages
        for texte in decouper(passage["contenu"])
    ]
    if not extraits and not images:
        raise ValueError("Aucun texte, tableau ou visuel exploitable dans ce PDF.")

    vecteurs_texte = vectoriser_textes([texte for _, _, texte in extraits])

    dossier_images = chemin_donnees("images_importees")
    figures = []

    for image in images:
        fichier = dossier_images / document / image["nom"]
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_bytes(image["donnees"])

        automatique = decrire_image(fichier)
        description = f"Description automatique à vérifier : {automatique}"
        if image["legende"]:
            description = f"Légende du PDF : {image['legende']}\n{description}"

        figures.append((
            str(fichier),
            image["page"],
            description,
            json.dumps(encoder_photo(fichier)),
        ))

    vecteurs_descriptions = vectoriser_textes([
        description for _, _, description, _ in figures
    ])

    with psycopg.connect(URL, connect_timeout=10) as base:
        base.execute("SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)", (document,))
        base.execute("DELETE FROM passages WHERE document = %s", (document,))
        base.execute("DELETE FROM images WHERE document = %s", (document,))

        with base.cursor() as curseur:
            curseur.executemany("""
                INSERT INTO passages (document, page, type, contenu, embedding)
                VALUES (%s, %s, %s, %s, %s::vector)
            """, [
                (document, page, type_passage, texte, vecteur)
                for (page, type_passage, texte), vecteur in zip(
                    extraits, vecteurs_texte, strict=True
                )
            ])

            curseur.executemany("""
                INSERT INTO images (
                    fichier, document, page, description,
                    embedding_image, embedding_description
                )
                VALUES (%s, %s, %s, %s, %s::vector, %s::vector)
            """, [
                (fichier, document, page, description, vecteur_image, vecteur_texte)
                for (fichier, page, description, vecteur_image), vecteur_texte in zip(
                    figures, vecteurs_descriptions, strict=True
                )
            ])

    return document, pages, len(extraits), len(figures)
