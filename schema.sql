CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS passages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document text NOT NULL, page integer NOT NULL, type text NOT NULL,
    contenu text NOT NULL, embedding vector(768) NOT NULL
);
CREATE INDEX IF NOT EXISTS passages_document ON passages(document);
CREATE TABLE IF NOT EXISTS images (
    fichier text PRIMARY KEY, document text NOT NULL, page integer NOT NULL,
    description text NOT NULL, embedding_image vector(512) NOT NULL,
    embedding_description vector(768) NOT NULL
);
CREATE INDEX IF NOT EXISTS images_document ON images(document);
