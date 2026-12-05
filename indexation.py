import json
from pathlib import Path

import psycopg

fichier = Path("resultats/embeddings.json")
passages = json.loads(fichier.read_text(encoding="utf-8"))
documents = sorted({p["document"] for p in passages})
url = "postgresql://maintidoc:maintidoc_local@127.0.0.1:5433/maintidoc"

with psycopg.connect(url, connect_timeout=5) as base:
    base.execute("CREATE EXTENSION IF NOT EXISTS vector")
    base.execute("""
        CREATE TABLE IF NOT EXISTS passages (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            document text NOT NULL,
            page integer NOT NULL,
            type text NOT NULL,
            contenu text NOT NULL,
            embedding vector(768) NOT NULL
        )
    """)

    base.execute("DELETE FROM passages WHERE document = ANY(%s)", (documents,))

    with base.cursor() as curseur:
        curseur.executemany("""
            INSERT INTO passages (document, page, type, contenu, embedding)
            VALUES (%s, %s, %s, %s, %s::vector)
        """, [
            (p["document"], p["page"], p["type"], p["contenu"],
             json.dumps(p["embedding"]))
            for p in passages
        ])

    bilan = base.execute("""
        SELECT type, count(*) FROM passages
        WHERE document = ANY(%s)
        GROUP BY type ORDER BY type
    """, (documents,)).fetchall()

for type_passage, total in bilan:
    print(f"{type_passage} : {total}")
