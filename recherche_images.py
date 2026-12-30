import argparse
import json
import subprocess
from pathlib import Path
from functools import lru_cache

import psycopg

from recherche import DOCUMENT_DEMO

from configuration import url_postgres, stockage
from vectorisation import encoder_textes

URL = url_postgres()
DOCKER = "/Applications/Docker.app/Contents/Resources/bin/docker"


@lru_cache(maxsize=1)
def charger_clip():
    import open_clip
    modele, _, preparer = open_clip.create_model_and_transforms(
        "ViT-B-32",
        pretrained="laion2b_s34b_b79k",
    )
    modele.eval()
    return modele, preparer


def encoder_photo(fichier):
    import torch
    from PIL import Image
    modele, preparer = charger_clip()

    with Image.open(fichier) as image:
        pixels = preparer(image.convert("RGB")).unsqueeze(0)

    with torch.inference_mode():
        vecteur = modele.encode_image(pixels).float()
        return torch.nn.functional.normalize(vecteur, dim=1)[0].tolist()


def chercher_images(texte=None, photo=None, limite=3, *, document=DOCUMENT_DEMO, page=None):
    if photo is not None:
        colonne = "embedding_image"
        vecteur = encoder_photo(photo)
    else:
        colonne = "embedding_description"
        vecteur = encoder_textes([texte], requete=True)[0]

    if stockage() == "qdrant":
        from stockage_qdrant import rechercher
        return rechercher(vecteur, document=document, images=True, photo=photo is not None, limite=limite, page=page)

    requete = f"""
        SELECT document, page, fichier, description,
               {colonne} <=> %s::vector AS distance
        FROM images
        WHERE document = %s
        ORDER BY distance, fichier
        LIMIT %s
    """
    params = [json.dumps(vecteur), document]
    if page is not None:
        requete = requete.replace("WHERE document = %s", "WHERE document = %s AND page = %s")
        params.append(page)
    params.append(limite)

    try:
        with psycopg.connect(URL, connect_timeout=5) as base:
            return base.execute(
                requete, tuple(params)
            ).fetchall()
    except psycopg.errors.ConnectionTimeout:
        requete_psql = requete.replace("%s", ":'vecteur'", 1)
        requete_psql = requete_psql.replace("%s", ":'document'", 1)
        if page is not None:
            requete_psql = requete_psql.replace("%s", ":'page'", 1)
        requete_psql = requete_psql.replace("%s", ":'limite'", 1)

        sql = f"""
            SELECT COALESCE(
                json_agg(
                    json_build_array(document, page, fichier, description, distance)
                    ORDER BY distance, fichier
                ),
                '[]'::json
            )
            FROM ({requete_psql}) AS resultats;
        """

        compose = Path(__file__).resolve().with_name("compose.yaml")
        resultat = subprocess.run(
            [
                DOCKER,
                "compose", "-f", str(compose),
                "exec", "-T", "postgres",
                "psql", "-XAtq", "-U", "maintidoc", "-d", "maintidoc",
                "-v", "ON_ERROR_STOP=1",
                "-v", f"vecteur={params[0]}",
                "-v", f"document={document}",
                "-v", f"page={page}",
                "-v", f"limite={limite}",
            ],
            input=sql,
            text=True,
            capture_output=True,
            timeout=25,
        )
        if resultat.returncode != 0:
            raise RuntimeError(
                "PostgreSQL via Docker : " + resultat.stderr.strip()
            )
        return json.loads(resultat.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    entree = parser.add_mutually_exclusive_group(required=True)
    entree.add_argument("--texte")
    entree.add_argument("--photo")
    parser.add_argument("--document", default=DOCUMENT_DEMO)
    args = parser.parse_args()

    images = chercher_images(
        texte=args.texte,
        photo=args.photo,
        document=args.document,
    )

    if not images:
        print(f"Aucune image trouvée pour {args.document}.")

    for rang, (document, page, fichier, description, distance) in enumerate(
        images, start=1
    ):
        print(f"\n{rang}. {document} — page {page}")
        print(f"Similarité : {1 - distance:.3f}")
        print(f"Image : {fichier}")
        print(description)
