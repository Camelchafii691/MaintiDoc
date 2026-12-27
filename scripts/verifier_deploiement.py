"""Contrôles HTTP locaux de la démonstration, sans création de ticket ni réindexation."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

import httpx

RACINE = Path(__file__).resolve().parents[1]
DOCUMENT = 'manuel-maintenance-Goulds-e-HM-518bcc3e0f1b.pdf'


def verifier(args):
    for url in (args.api, args.web):
        if urlparse(url).hostname not in {'127.0.0.1', 'localhost', '::1'}:
            raise ValueError('Les contrôles et identités sont réservés aux services locaux.')
    sortie = Path(args.output).resolve()
    if not sortie.is_relative_to((RACINE / 'resultats').resolve()):
        raise ValueError('Le rapport doit rester dans resultats/.')
    utilisateurs = json.loads((RACINE / '.secrets/identities.json').read_text())['users']
    choix = [u for u in utilisateurs if u['id'] == args.user] if args.user else utilisateurs
    if len(choix) != 1:
        raise ValueError('Précise --user si plusieurs identités sont configurées.')
    utilisateur = choix[0]
    rapport = {'date_utc': datetime.now(timezone.utc).isoformat(), 'api': args.api,
               'web': args.web, 'controles': {}, 'generation_effectuee': not args.skip_generation,
               'portee': 'Contrôles HTTP ; ne prouve pas à lui seul le rendu du navigateur ou Telegram.'}

    def noter(nom, condition):
        rapport['controles'][nom] = bool(condition)
        print(f"{nom} : {'OK' if condition else 'ÉCHEC'}", flush=True)

    with httpx.Client(timeout=600, base_url=args.api) as client:
        noter('api_sante', client.get('/health').status_code == 200)
        noter('refus_sans_identite', client.get('/documents').status_code == 401)
        client.headers['Authorization'] = 'Bearer ' + utilisateur['api_key']
        r = client.get('/me')
        r.raise_for_status()
        noter('identite_authentifiee', r.json()['id'] == utilisateur['id'])
        r = client.get('/documents')
        r.raise_for_status()
        noter('manuel_autorise_present', args.document in r.json()['documents'])
        if args.document not in r.json()['documents']:
            raise ValueError('Indexer et autoriser le manuel de démonstration avant ce contrôle.')
        r = client.post('/ask', data={'document': 'document-non-autorise-demo.pdf',
                                      'question': 'Quelles pièces utiliser ?'})
        noter('refus_document_non_autorise', r.status_code == 403)
        r = client.get('/equipment/POMPE-01/history')
        r.raise_for_status()
        noter('historique_mcp_simule', r.json().get('simulation') is True)
        r = client.get('/equipment/POMPE-01/tickets')
        r.raise_for_status()
        noter('lecture_tickets_simules', r.json().get('simulation') is True)
        if not args.skip_generation:
            r = client.post('/ask', data={'document': args.document,
                'question': 'Selon la section Spare parts, quelles pièces faut-il utiliser ?'})
            r.raise_for_status()
            reponse = r.json()
            citations = reponse.get('citations', [])
            noter('reponse_pieces_page_3', bool(citations) and all(
                c['document'] == args.document and c['page'] == 3
                and 'original spare parts' in c['extrait'].lower() for c in citations))
            noter('reponse_sans_ticket', reponse.get('brouillon') is None)
            rapport['reponse_documentaire'] = reponse
    with httpx.Client(timeout=20) as web:
        noter('streamlit_sante', web.get(args.web.rstrip('/') + '/_stcore/health').status_code == 200)
    rapport['valide'] = all(rapport['controles'].values())
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2) + '\n')
    print('Rapport local :', sortie)
    return rapport['valide']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api', default='http://127.0.0.1:8000')
    parser.add_argument('--web', default='http://127.0.0.1:8501')
    parser.add_argument('--user')
    parser.add_argument('--document', default=DOCUMENT)
    parser.add_argument('--output', default=str(RACINE / 'resultats/verification-docker.json'))
    parser.add_argument('--skip-generation', action='store_true', help='Contrôles de démarrage uniquement.')
    args = parser.parse_args()
    try:
        sys.exit(0 if verifier(args) else 1)
    except Exception as erreur:
        # Ne pas exposer les clés, les en-têtes ou des réponses de service brutes.
        print('Vérification interrompue :', type(erreur).__name__, file=sys.stderr)
        sys.exit(1)
