# MaintiDoc — TP 1

MaintiDoc est un assistant documentaire pour les techniciens de maintenance. Il indexe les textes, tableaux et images d’un PDF et répond aux questions en citant le document et les pages utilisées. Une photo jointe peut être comparée aux figures indexées.

| Fonction | Implémentation |
| --- | --- |
| Lecture du PDF | LlamaIndex et PyMuPDF pour le texte, les tableaux et les images intégrées |
| Indexation | Nomic Embed Text via Ollama pour les passages et les descriptions, PostgreSQL avec PGVector pour la recherche par similarité |
| Recherche d’images | OpenCLIP ViT-B/32 pour comparer les visuels, Moondream pour générer les descriptions, légendes du PDF lorsqu’elles sont disponibles |
| Réponse sourcée | Agent LangChain et Qwen3 via Ollama, avec des outils de recherche dans le texte et les tableaux, de recherche de figures et de comparaison de photos |
| Interface | Streamlit pour importer, analyser et indexer les PDF, puis poser des questions |

## Installation

Installer Docker avec Compose, Ollama et `uv`. Démarrer Docker et Ollama, puis exécuter ces commandes à la racine du dépôt.

```sh
uv sync --locked
ollama pull qwen3:4b
ollama pull nomic-embed-text
ollama pull moondream:1.8b
docker compose up -d --wait
```

Si `docker` n’est pas dans le `PATH` sur macOS, utiliser `"/Applications/Docker.app/Contents/Resources/bin/docker"` dans les commandes Docker. PostgreSQL écoute sur le port `5433` et Ollama sur le port `11434`. OpenCLIP télécharge ses poids lors de la première indexation d’un PDF contenant des images.

### Initialiser PGVector

Sur une base neuve, exécuter ce bloc avant le premier import. Il peut être relancé sur une base déjà initialisée.

```sh
docker compose exec -T postgres psql -U maintidoc -d maintidoc -v ON_ERROR_STOP=1 <<'SQL'
BEGIN;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS passages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document text NOT NULL,
    page integer NOT NULL,
    type text NOT NULL,
    contenu text NOT NULL,
    embedding vector(768) NOT NULL
);

CREATE TABLE IF NOT EXISTS images (
    fichier text PRIMARY KEY,
    document text NOT NULL,
    page integer NOT NULL,
    description text NOT NULL,
    embedding_image vector(512) NOT NULL,
    embedding_description vector(768) NOT NULL
);
COMMIT;
SQL
```

### Lancer Streamlit

```sh
uv run streamlit run app.py
```

Ouvrir l’adresse affichée dans le terminal, généralement `http://localhost:8501`. Dans **Importer un PDF**, sélectionner le fichier puis cliquer sur **Indexer le PDF**. Attendre la confirmation avant de poser une question. Répéter l’import pour interroger un autre document.

## Démonstration

| PDF | Question | Réponse attendue |
| --- | --- | --- |
| `documents/manuel-maintenance-Goulds-e-HM.pdf` | Quel type de pièces de rechange faut-il utiliser pour remplacer un composant usé ou défectueux ? | Des pièces de rechange d’origine uniquement. Page 3 du PDF, section 1.5 « Spare parts ». |
| `documents/attention-is-all-you-need.pdf` | Combien de couches identiques contient l’encodeur du Transformer ? | Six couches, page 3 du PDF. |

Pour essayer la recherche visuelle, joindre une capture de la figure 1 de l’article et demander à quelle figure elle correspond. Vérifier que le résultat mentionne la figure 1 à la page 3.

Les numéros cités correspondent aux pages du fichier PDF. Les descriptions d’images sont générées automatiquement et peuvent être vérifiées dans le document. Le lecteur traite les PDF dotés d’une couche texte et extrait les images intégrées ainsi que les tableaux détectés par PyMuPDF.
