"""Crée une identité locale privée et autorise seulement les PDF présents."""
import hashlib
import json
import os
import secrets
from pathlib import Path

racine = Path(__file__).resolve().parents[1]
dossier = racine/'.secrets'
dossier.mkdir(exist_ok=True, mode=0o700)
fichier = dossier/'identities.json'
if fichier.exists():
    raise SystemExit('Identités déjà présentes : aucun secret modifié.')
documents = []
for pdf in sorted((racine/'documents').glob('*.pdf')):
    documents.extend([pdf.name, f'{pdf.stem}-{hashlib.sha256(pdf.read_bytes()).hexdigest()[:12]}.pdf'])
configuration = {'users': [{'id': 'technicien-demo', 'api_key': secrets.token_urlsafe(32),
    'documents': documents, 'equipment_ids': ['POMPE-01', 'COMPRESSEUR-01'],
    'permissions': ['documents:read', 'documents:upload', 'history:read', 'tickets:read', 'tickets:prepare', 'tickets:approve']}]}
fd = os.open(fichier, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
with os.fdopen(fd, 'w') as f:
    json.dump(configuration, f, ensure_ascii=False, indent=2)
print(f'Identité locale créée dans {fichier}. La clé n’est pas affichée dans les journaux.')
