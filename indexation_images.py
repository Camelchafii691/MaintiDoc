import json
from pathlib import Path

import ollama
import psycopg

descriptions = {
    "page-03-image-11.png": (
        "Figure 1. Transformer model architecture showing the encoder and "
        "decoder stacks, attention blocks and positional encoding."
    ),
    "page-04-image-16.png": (
        "Figure 2. Scaled dot-product attention showing matrix "
        "multiplication, scaling, optional masking and softmax."
    ),
    "page-04-image-18.png": (
        "Figure 2. Multi-head attention showing parallel attention heads, "
        "linear projections and concatenation."
    ),
}

fichier = Path("resultats/embeddings_images.json")
images = json.loads(fichier.read_text(encoding="utf-8"))
legendes = [descriptions[Path(image["fichier"]).name] for image in images]

reponse = ollama.embed(
    model="nomic-embed-text",
    input=["search_document: " + legende for legende in legendes],
)

url = "postgresql://maintidoc:maintidoc_local@127.0.0.1:5433/maintidoc"

with psycopg.connect(url, connect_timeout=5) as base:
    base.execute("""
        CREATE TABLE IF NOT EXISTS images (
            fichier text PRIMARY KEY,
            document text NOT NULL,
            page integer NOT NULL,
            description text NOT NULL,
            embedding_image vector(512) NOT NULL,
            embedding_description vector(768) NOT NULL
        )
    """)

    with base.cursor() as curseur:
        curseur.executemany("""
            INSERT INTO images (
                fichier, document, page, description,
                embedding_image, embedding_description
            )
            VALUES (%s, %s, %s, %s, %s::vector, %s::vector)
            ON CONFLICT (fichier) DO UPDATE SET
                document = EXCLUDED.document,
                page = EXCLUDED.page,
                description = EXCLUDED.description,
                embedding_image = EXCLUDED.embedding_image,
                embedding_description = EXCLUDED.embedding_description
        """, [
            (
                image["fichier"], image["document"], image["page"], legende,
                json.dumps(image["embedding"]), json.dumps(vecteur_texte),
            )
            for image, legende, vecteur_texte in zip(
                images, legendes, reponse.embeddings, strict=True
            )
        ])

    resultat = base.execute("""
        SELECT page, description FROM images ORDER BY page, fichier
    """).fetchall()

print(f"Images indexées : {len(resultat)}")
for page, description in resultat:
    print(f"Page {page} — {description}")