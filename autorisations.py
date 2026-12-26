"""Identités explicites, aucune identité privilégiée par défaut."""
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Identite:
    id: str
    documents: tuple[str, ...]
    equipements: tuple[str, ...]
    permissions: tuple[str, ...]

    def autoriser(self, permission, *, document=None, equipement=None):
        if permission not in self.permissions:
            raise PermissionError("Permission refusée.")
        if document is not None and document not in self.documents:
            raise PermissionError("Document non autorisé.")
        if equipement is not None and equipement not in self.equipements:
            raise PermissionError("Équipement non autorisé.")


def authentifier(jeton):
    fichier = os.getenv("MAINTIDOC_IDENTITIES_FILE")
    if not fichier or not jeton:
        raise PermissionError("Authentification requise.")
    donnees = json.loads(Path(fichier).read_text())
    for utilisateur in donnees["users"]:
        cle = utilisateur.get("api_key", "")
        if cle and secrets.compare_digest(jeton, cle):
            return Identite(
                utilisateur["id"], tuple(utilisateur.get("documents", [])),
                tuple(utilisateur.get("equipment_ids", [])),
                tuple(utilisateur.get("permissions", [])),
            )
    raise PermissionError("Identifiants invalides.")
