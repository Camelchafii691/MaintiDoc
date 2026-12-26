"""Configuration commune au backend, au MCP et aux clients."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parent


def chemin_donnees(nom):
    dossier = Path(os.getenv("MAINTIDOC_DATA_DIR", str(RACINE / "resultats")))
    dossier.mkdir(parents=True, exist_ok=True)
    return dossier / nom


def url_postgres():
    return os.getenv("DATABASE_URL", "postgresql://maintidoc:maintidoc_local@127.0.0.1:5433/maintidoc")


def modele_chat():
    return os.getenv("MAINTIDOC_CHAT_MODEL", "qwen3:4b")


def modele_vision():
    return os.getenv("MAINTIDOC_VISION_MODEL", "moondream:1.8b")
