"""Tester le manuel Goulds autorisé avec le stockage sélectionné, sans exposer les clés."""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from api import app, file_appels
from autorisations import authentifier
from configuration import chemin_donnees, stockage, url_postgres
from recherche import chercher_passages
from recherche_images import chercher_images
from pertinence import correspond_section, intitules_section


def compter(document):
    if stockage() == 'qdrant':
        from stockage_qdrant import client_qdrant, collection, filtre_document
        return {nom: client_qdrant().count(collection(nom), count_filter=filtre_document(document), exact=True).count
                for nom in ('passages', 'images')}
    import psycopg
    with psycopg.connect(url_postgres(), connect_timeout=10) as base:
        return {nom: base.execute(f'SELECT count(*) FROM {nom} WHERE document=%s', (document,)).fetchone()[0]
                for nom in ('passages', 'images')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--user', help='Identifiant local ; par défaut première identité autorisée')
    parser.add_argument('--skip-index', action='store_true', help='Vérifier un index existant sans le modifier')
    parser.add_argument('--skip-answer', action='store_true', help='Vérifier la recherche sans génération LLM')
    args = parser.parse_args()
    donnees = args.pdf.read_bytes()
    doc = f'{args.pdf.stem}-{hashlib.sha256(donnees).hexdigest()[:12]}.pdf'
    utilisateurs = json.loads(Path(os.environ['MAINTIDOC_IDENTITIES_FILE']).read_text())['users']
    utilisateur = next((u for u in utilisateurs if doc in u.get('documents', []) and
                        (not args.user or u['id'] == args.user)), None)
    if utilisateur is None:
        raise PermissionError('Aucune identité autorisée pour cette version du PDF.')
    cle = utilisateur['api_key']
    identite = authentifier(cle)
    identite.autoriser('documents:read', document=doc)
    if not args.skip_index:
        identite.autoriser('documents:upload')
    rapport = {'date': datetime.now(timezone.utc).isoformat(), 'stockage': stockage(), 'document': doc}
    sortie = chemin_donnees(f'verification-stockage-{stockage()}.json')
    file_appels.clear()
    with TestClient(app, raise_server_exceptions=False) as client:
        entetes = {'Authorization': 'Bearer ' + cle}
        def requete(methode, route, **kwargs):
            r = client.request(methode, route, headers=entetes, **kwargs)
            r.raise_for_status()
            return r.json()
        if not args.skip_index:
            for numero in (1, 2):
                print(f'Indexation {numero}/2 : {doc}', flush=True)
                rapport[f'import_{numero}'] = requete('POST', '/documents', files={'pdf': (args.pdf.name, donnees, 'application/pdf')})
                rapport[f'comptage_{numero}'] = compter(doc)
            assert rapport['comptage_1'] == rapport['comptage_2'], rapport
            assert rapport['comptage_2'] == {'passages': rapport['import_2']['extraits'], 'images': rapport['import_2']['images']}
            # Conserver le contrôle de réindexation même si le LLM échoue ensuite.
            rapport['statut'] = 'reindexation_validee_reponse_a_verifier'
            sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
        elif sortie.exists():
            precedent = json.loads(sortie.read_text())
            if precedent.get('document') == doc:
                for cle in ('import_1', 'import_2', 'comptage_1', 'comptage_2'):
                    if cle in precedent:
                        rapport[cle] = precedent[cle]
        rapport['comptage_actuel'] = compter(doc)
        assert doc in requete('GET', '/documents')['documents']
        question = 'According to the Spare parts section, which spare parts must be used?'
        passages = chercher_passages(question, limite=5, document=doc)
        assert passages and all(p[0] == doc for p in passages)
        assert any(p[1] == 3 and 'spare parts' in p[3].lower() for p in passages), passages
        images = chercher_images(texte='pump diagram', document=doc)
        assert images and all(p[0] == doc for p in images)
        photo = Path(images[0][2])
        photos = chercher_images(photo=photo, document=doc)
        assert photos and all(p[0] == doc for p in photos)
        rapport['recherche'] = {'pages': [p[1] for p in passages], 'images': len(images), 'clip': True}
        interdit = 'document-non-autorise.pdf'
        assert interdit not in identite.documents
        r = client.post('/ask', headers=entetes, data={'question': question, 'document': interdit})
        assert r.status_code == 403
        rapport['document_non_autorise'] = r.status_code
        if not args.skip_answer:
            print('Vérification de la réponse documentaire...', flush=True)
            reponse = requete('POST', '/ask', data={'question': 'Selon la section Spare parts, quelles pièces faut-il utiliser ? Cite le manuel et sa page.', 'document': doc})
            assert reponse['citations'] and all(c['document'] == doc for c in reponse['citations']), reponse
            assert any(c['page'] == 3 and 'original spare parts' in c['extrait'].lower()
                       for c in reponse['citations']), reponse
            assert all(correspond_section(c['extrait'], intitules_section('Selon la section Spare parts, quelles pièces utiliser ?'))
                       for c in reponse['citations']), reponse
            assert 'origine' in reponse['reponse'].lower() or 'original' in reponse['reponse'].lower(), reponse
            rapport['reponse'] = reponse
    rapport['statut'] = 'valide'
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
    print(f'VALIDÉ : {sortie}', flush=True)


if __name__ == '__main__':
    main()
