import argparse
import json
import subprocess
from pathlib import Path

import psycopg

DOCUMENT_DEMO = "attention-is-all-you-need.pdf"
from configuration import url_postgres, stockage
from vectorisation import encoder_textes
from pertinence import enrichir_requete, prioriser_termes, termes_techniques

URL = url_postgres()
DOCKER = "/Applications/Docker.app/Contents/Resources/bin/docker"


def chercher_passages(question, limite=3, *, document=DOCUMENT_DEMO, tableaux=False):
    taille = max(20, limite) if termes_techniques(question) else limite
    passages = _chercher_vecteurs(enrichir_requete(question), taille, document, tableaux)
    return prioriser_termes(question, passages)[:limite]


def _chercher_vecteurs(question, limite, document, tableaux):
    vecteurs = encoder_textes([question], requete=True)
    if stockage() == "qdrant":
        from stockage_qdrant import rechercher
        return rechercher(vecteurs[0], document=document, limite=limite, tableaux=tableaux)
    vecteur = json.dumps(vecteurs[0])

    requete = """
        SELECT document, page, type, contenu,
               embedding <=> %s::vector AS distance
        FROM passages
        WHERE document = %s
        ORDER BY distance, id
        LIMIT %s
    """
    if tableaux:
        requete = requete.replace("WHERE document = %s", "WHERE document = %s AND type = 'tableau'")

    try:
        with psycopg.connect(URL, connect_timeout=5) as base:
            return base.execute(requete, (vecteur, document, limite)).fetchall()
    except psycopg.errors.ConnectionTimeout:
        requete_psql = requete.replace("%s", ":'vecteur'", 1)
        requete_psql = requete_psql.replace("%s", ":'document'", 1)
        requete_psql = requete_psql.replace("%s", ":'limite'", 1)

        sql = f"""
            SELECT COALESCE(
                json_agg(
                    json_build_array(document, page, type, contenu, distance)
                    ORDER BY distance
                ),
                '[]'::json
            )
            FROM ({requete_psql}) AS resultats;
        """

        compose = Path(__file__).resolve().with_name("compose.yaml")
        resultat = subprocess.run(
            [
                DOCKER, "compose", "-f", str(compose),
                "exec", "-T", "postgres", "psql", "-XAtq",
                "-U", "maintidoc", "-d", "maintidoc",
                "-v", "ON_ERROR_STOP=1",
                "-v", f"vecteur={vecteur}",
                "-v", f"document={document}",
                "-v", f"limite={limite}",
            ],
            input=sql,
            text=True,
            capture_output=True,
            timeout=25,
        )

        if resultat.returncode != 0:
            raise RuntimeError("PostgreSQL via Docker : " + resultat.stderr.strip())

        return json.loads(resultat.stdout)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--document", default=DOCUMENT_DEMO)
    args = parser.parse_args()

    passages = chercher_passages(args.question, document=args.document)
    for rang, (document, page, type_passage, contenu, distance) in enumerate(
        passages, start=1
    ):
        print(f"\n{rang}. {document} — page {page} — {type_passage}")
        print(f"Similarité : {1 - distance:.3f}")
        print(contenu)
