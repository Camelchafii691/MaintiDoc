"""uv run --env-file .env python lancer_web.py : aucune clé à copier."""
import argparse
import json
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description='Lancer MaintiDoc localement avec connexion automatique.')
    parser.add_argument('--user', help='Identifiant applicatif si plusieurs utilisateurs sont configurés.')
    parser.add_argument('--port', type=int, default=8501)
    args = parser.parse_args()
    fichier = os.getenv('MAINTIDOC_IDENTITIES_FILE')
    if not fichier:
        parser.error('Lance avec uv run --env-file .env python lancer_web.py')
    utilisateurs = json.loads(Path(fichier).read_text())['users']
    identifiant = args.user
    if not identifiant:
        if len(utilisateurs) != 1:
            parser.error('Plusieurs identités : précise --user identifiant.')
        identifiant = utilisateurs[0]['id']
    if not any(u['id'] == identifiant and u.get('api_key') for u in utilisateurs):
        parser.error('Identité locale introuvable.')
    environnement = dict(os.environ, MAINTIDOC_LOCAL_USER=identifiant)
    # Aucun secret n'est placé dans la ligne de commande ou affiché.
    os.execvpe(sys.executable, [sys.executable, '-m', 'streamlit', 'run',
        str(Path(__file__).with_name('app.py')), '--server.address', '127.0.0.1',
        '--server.port', str(args.port)], environnement)


if __name__ == '__main__':
    main()
