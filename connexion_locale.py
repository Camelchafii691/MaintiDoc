"""Identité automatique réservée à l'interface liée à la boucle locale."""
import json
import os
from pathlib import Path


def jeton_local(adresse):
    identifiant = os.getenv('MAINTIDOC_LOCAL_USER')
    if not identifiant:
        return None
    if adresse not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('La connexion automatique exige une interface limitée à localhost.')
    fichier = os.getenv('MAINTIDOC_IDENTITIES_FILE')
    if not fichier:
        raise ValueError('Configure MAINTIDOC_IDENTITIES_FILE pour la connexion locale.')
    utilisateurs = json.loads(Path(fichier).read_text())['users']
    for utilisateur in utilisateurs:
        if utilisateur['id'] == identifiant and utilisateur.get('api_key'):
            return utilisateur['api_key']
    raise ValueError('Identité locale introuvable.')
