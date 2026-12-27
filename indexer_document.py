import hashlib
import json
from pathlib import Path

import psycopg

from description_images import decrire_image
from lecture_document import lire_document, formater_ligne
from recherche_images import URL, encoder_photo
from configuration import chemin_donnees, stockage
from vectorisation import encoder_textes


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
    return encoder_textes(textes)


def preparer_extraits(passages, document):
    extraits = []
    for passage in passages:
        contenu = passage["contenu"]
        if passage["type"] == "tableau":
            if "symptome" in passage:
                contenu = formater_ligne(passage["symptome"], passage["solutions"], document, passage["page"])
            elif "document" in passage:
                contenu = contenu.replace(f"\nDocument : {passage['document']}\n", f"\nDocument : {document}\n")
            morceaux = [contenu] if contenu.strip() else []
        else:
            morceaux = decouper(contenu)
        extraits.extend((passage["page"], passage["type"], texte) for texte in morceaux)
    return extraits


def indexer_document(chemin, nom_original):
    empreinte = hashlib.sha256(chemin.read_bytes()).hexdigest()
    document = f"{Path(nom_original).stem}-{empreinte[:12]}.pdf"
    pages, passages, images = lire_document(chemin)

    extraits = preparer_extraits(passages, document)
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
            encoder_photo(fichier),
        ))

    vecteurs_descriptions = vectoriser_textes([
        description for _, _, description, _ in figures
    ])

    if stockage() == "qdrant":
        from stockage_qdrant import enregistrer_document
        enregistrer_document(document, empreinte, extraits, vecteurs_texte, figures, vecteurs_descriptions)
        return document, pages, len(extraits), len(figures)

    with psycopg.connect(URL, connect_timeout=10) as base:
        base.execute("SELECT pg_advisory_xact_lock(hashtext(%s)::bigint)", (document,))
        base.execute("DELETE FROM passages WHERE document = %s", (document,))
        base.execute("DELETE FROM images WHERE document = %s", (document,))

        with base.cursor() as curseur:
            curseur.executemany("""
                INSERT INTO passages (document, page, type, contenu, embedding)
                VALUES (%s, %s, %s, %s, %s::vector)
            """, [
                (document, page, type_passage, texte, json.dumps(vecteur))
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
                (fichier, document, page, description, json.dumps(vecteur_image), json.dumps(vecteur_texte))
                for (fichier, page, description, vecteur_image), vecteur_texte in zip(
                    figures, vecteurs_descriptions, strict=True
                )
            ])

    return document, pages, len(extraits), len(figures)
