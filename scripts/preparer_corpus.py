"""Télécharge le premier lot local sans modifier les ACL ou les index."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import httpx
import pymupdf

RACINE = Path(__file__).resolve().parents[1]
MAX_OCTETS = 32 * 1024 * 1024


def chemin_local(racine, relatif):
    cible = (racine / relatif).resolve()
    if not cible.is_relative_to((racine / 'documents').resolve()) or cible.suffix.lower() != '.pdf':
        raise ValueError('Le fichier doit rester dans documents/ et être un PDF.')
    return cible


def telecharger(document, attendu=None):
    cible = chemin_local(RACINE, document['local_path'])
    if cible.exists():
        if attendu and hashlib.sha256(cible.read_bytes()).hexdigest() != attendu:
            raise ValueError(f"{document['id']} : fichier modifié ; aucun remplacement effectué.")
        return cible
    contenu = bytearray()
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        with client.stream('GET', document['download_url']) as reponse:
            reponse.raise_for_status()
            if reponse.url.scheme != 'https':
                raise ValueError('Un téléchargement HTTPS est requis.')
            for bloc in reponse.iter_bytes():
                contenu.extend(bloc)
                if len(contenu) > MAX_OCTETS:
                    raise ValueError('Manuel supérieur à 32 Mo.')
    if not contenu.startswith(b'%PDF-'):
        raise ValueError(f"{document['id']} : le serveur ne renvoie pas un PDF.")
    empreinte = hashlib.sha256(contenu).hexdigest()
    if attendu and empreinte != attendu:
        raise ValueError(f"{document['id']} : version distante modifiée ; révision nécessaire.")
    with pymupdf.open(stream=bytes(contenu), filetype='pdf') as pdf:
        if pdf.needs_pass or not 1 <= len(pdf) <= 200:
            raise ValueError('PDF protégé ou hors limite de 200 pages.')
    cible.parent.mkdir(parents=True, exist_ok=True)
    with cible.open('xb') as sortie:
        sortie.write(contenu)
    return cible


def inspecter(cible):
    textes, images, tableaux, dessins = [], [], [], []
    with pymupdf.open(cible) as pdf:
        if pdf.needs_pass or not 1 <= len(pdf) <= 200:
            raise ValueError('PDF protégé ou hors limite de 200 pages.')
        couverture = ' '.join(pdf[0].get_text().split())[:180]
        for numero, page in enumerate(pdf, 1):
            if sum(c.isalpha() for c in page.get_text()) >= 30:
                textes.append(numero)
            if page.get_images(full=True):
                images.append(numero)
            if page.get_drawings():
                dessins.append(numero)
            if page.find_tables(strategy='lines_strict').tables:
                tableaux.append(numero)
        total = len(pdf)
    return {'sha256': hashlib.sha256(cible.read_bytes()).hexdigest(),
        'bytes': cible.stat().st_size, 'pages': total, 'text_pages': textes,
        'embedded_image_pages': images, 'vector_drawing_pages': dessins,
        'table_pages': tableaux, 'cover_text': couverture,
        'text_image_table_detected': bool(textes and (images or dessins) and tableaux),
        'ocr_needed': not bool(textes)}


def executer(download=False):
    sources = json.loads((RACINE / 'corpus/sources.json').read_text())
    fichier = RACINE / 'corpus/catalogue.json'
    precedent = json.loads(fichier.read_text()) if fichier.exists() else {}
    empreintes = {x['id']: x['inspection']['sha256'] for x in precedent.get('documents', [])}
    rapport = []
    for document in sources['documents']:
        if download:
            telecharger(document, empreintes.get(document['id']))
        cible = chemin_local(RACINE, document['local_path'])
        controle = inspecter(cible)
        if empreintes.get(document['id'], controle['sha256']) != controle['sha256']:
            raise ValueError(f"{document['id']} : empreinte différente du catalogue.")
        rapport.append({**document, 'inspection': controle,
            'indexed_document_id': f"{cible.stem}-{controle['sha256'][:12]}.pdf",
            'authorization_status': 'à confirmer', 'indexed': False})
        print(f"Contrôlé : {document['id']} · {controle['pages']} pages · {len(controle['table_pages'])} pages de tableaux", flush=True)
    if len({x['inspection']['sha256'] for x in rapport}) != len(rapport):
        raise ValueError('Des documents identiques sont présents sous plusieurs noms.')
    resultat = {'schema_version': 1, 'checked_at_utc': datetime.now(timezone.utc).isoformat(),
        'families': {f: sum(x['family'] == f for x in rapport) for f in sorted({x['family'] for x in rapport})},
        'rights': sources['rights'], 'documents': rapport}
    fichier.write_text(json.dumps(resultat, ensure_ascii=False, indent=2)+'\n')
    lignes = ['# Catalogue du premier lot de maintenance', '',
        'Dix manuels récupérés pour examen local. Les empreintes identifient les versions exactes.', '',
        'Les droits d’utilisation et de redistribution restent à confirmer. Aucun nouvel accès applicatif ni aucune indexation ne sont accordés par ce script.', '',
        '| Famille | Fabricant / modèles | Version | Pages | Texte | Images ou tracés | Tableaux détectés |',
        '| --- | --- | --- | ---: | --- | --- | --- |']
    for x in rapport:
        c = x['inspection']
        lignes.append(f"| {x['family']} | {x['manufacturer']} — {', '.join(x['models'])} | {x['version']} | {c['pages']} | {'oui' if c['text_pages'] else 'non'} | {'oui' if c['embedded_image_pages'] or c['vector_drawing_pages'] else 'non'} | {len(c['table_pages'])} pages |")
    lignes += ['', 'URL, empreintes, pages de contrôle et identifiants : [catalogue.json](catalogue.json).', '',
        'Les PDF tiers restent locaux dans `documents/pompes/` et `documents/compresseurs/`.', '',
        'Récupération sur un autre poste :', '', '```sh',
        'uv run python scripts/preparer_corpus.py --download', '```', '',
        'Vérification des fichiers sans téléchargement :', '', '```sh',
        'uv run python scripts/preparer_corpus.py --check', '```', '',
        'Une version distante différente exige une nouvelle validation. Les fichiers existants ne sont jamais écrasés.', '']
    (RACINE / 'corpus/README.md').write_text('\n'.join(lignes))
    if not all(x['inspection']['text_image_table_detected'] for x in rapport):
        raise ValueError('Au moins un manuel nécessite une vérification complémentaire de ses modalités.')
    print('Catalogue vérifié :', resultat['families'], flush=True)
    return resultat


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--download', action='store_true')
    modes.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        executer(args.download)
    except (ValueError, OSError, httpx.HTTPError) as erreur:
        parser.exit(1, f'{erreur}\n')
