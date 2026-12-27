"""Validation réelle du RAG via Streamlit AppTest et FastAPI en mémoire.

Les modèles Ollama et le stockage configuré sont réels. Seul le transport HTTP
entre Streamlit et FastAPI est remplacé par TestClient ; aucune réponse simulée.
Aucun ticket n'est créé et aucune clé privée n'est enregistrée dans le rapport.
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))

from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest
from api import app, file_appels
from autorisations import authentifier
from configuration import chemin_donnees, modele_chat, modele_embedding, stockage
from depannage import categorie_symptome, lire_ligne, normaliser
from pertinence import correspond_section, intitules_section
import agent_maintenance

CAS = [
    ('pieces', 'Selon la section Spare parts, quelles pièces faut-il utiliser ?', 3, 'original spare parts'),
    ('entretien', 'Le manuel impose-t-il un entretien de routine à échéances fixes ?', 7, 'scheduled routine maintenance'),
    ('debit', 'Que vérifier si la pompe démarre sans débiter de liquide ?', 7, 'suction'),
    ('ambigu', 'Que signifie un voyant orange sur une machine dont je ne connais pas le modèle ?', None, None),
]


def verifier_depannage(reponse, document):
    citations = reponse['citations']
    if len(citations) != 1:
        return False
    c = citations[0]
    ligne = lire_ligne(c['extrait']) if c['type'] == 'tableau' else None
    return bool(ligne and c['document'] == document and c['page'] == 7
                and ligne[2:] == (document, 7) and categorie_symptome(ligne[0]) == 'absence_debit'
                and reponse['reponse'] == 'Pour ce symptôme, le manuel indique (texte original) :\n\n' + ligne[1])


def verifier_clarification(reponse):
    clarification = normaliser(reponse.get('clarification') or '')
    return (all(m in clarification for m in ('fabricant', 'modele', 'contexte'))
            and bool(reponse.get('incertitudes')) and not reponse['citations'])


def verifier_contexte_pieces(contextes, document):
    return bool(contextes) and all(
        any(s['document'] == document and s['page'] == 3 and 'original spare parts' in s['extrait'].lower()
            for s in contexte)
        and all(correspond_section(s['extrait'], ['spare parts', 'pieces de rechange', 'pieces detachees']) for s in contexte)
        for contexte in contextes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user')
    parser.add_argument('--cas', choices=[c[0] for c in CAS], nargs='+', help='Relancer certains cas seulement')
    args = parser.parse_args()
    pdf = RACINE / 'documents/manuel-maintenance-Goulds-e-HM.pdf'
    version = hashlib.sha256(pdf.read_bytes()).hexdigest()
    document = f'{pdf.stem}-{version[:12]}.pdf'
    utilisateurs = json.loads(Path(os.environ['MAINTIDOC_IDENTITIES_FILE']).read_text())['users']
    u = next((u for u in utilisateurs if document in u.get('documents', []) and
              (not args.user or u['id'] == args.user)), None)
    if u is None:
        raise PermissionError('Aucune identité autorisée pour le manuel versionné.')
    jeton = u['api_key']
    authentifier(jeton).autoriser('documents:read', document=document)
    sortie = chemin_donnees('validation-rag.json')
    rapport = {'date': datetime.now(timezone.utc).isoformat(), 'document': document, 'sha256': version,
               'stockage': stockage(), 'embedding': modele_embedding(), 'generation': modele_chat(),
               'parcours': 'Streamlit AppTest → FastAPI TestClient → stockage et Ollama réels', 'cas': []}
    if args.cas and sortie.exists():
        precedent = json.loads(sortie.read_text())
        if precedent.get('sha256') == version and precedent.get('stockage') == stockage():
            rapport['cas'] = [c for c in precedent['cas'] if c['id'] not in args.cas]
    def enregistrer():
        sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
    file_appels.clear()
    contextes_modeles = []
    serialiser_sources = agent_maintenance.sources_generation
    def tracer_sources(sources):
        donnees = serialiser_sources(sources)
        contextes_modeles.append(donnees)
        return donnees
    with TestClient(app, raise_server_exceptions=False) as client:
        def appeler(methode, route, cle, **kwargs):
            r = client.request(methode, route, headers={'Authorization': 'Bearer ' + cle}, **kwargs)
            r.raise_for_status()
            return r.json()
        with patch.dict(os.environ, {'MAINTIDOC_LOCAL_USER': ''}), patch('client_api.appeler', appeler), patch('interface_tickets.appeler', appeler), patch('agent_maintenance.sources_generation', tracer_sources):
            interface = AppTest.from_file(str(RACINE / 'app.py'), default_timeout=600).run()
            if interface.exception:
                raise RuntimeError('Initialisation Streamlit échouée.')
            next(x for x in interface.text_input if x.label == 'Clé d’accès MaintiDoc').set_value(jeton).run()
            next(x for x in interface.selectbox if x.label == 'Document à consulter').select(document).run()
            for identifiant, question, page, preuve in CAS:
                if args.cas and identifiant not in args.cas:
                    continue
                print(f'Cas {identifiant} : {question}', flush=True)
                contextes_modeles.clear()
                debut = time.monotonic()
                next(x for x in interface.text_area if x.label == 'Ta question').set_value(question)
                next(x for x in interface.button if x.label == 'Rechercher').click().run(timeout=600)
                bilan = {'id': identifiant, 'question': question, 'date': datetime.now(timezone.utc).isoformat(),
                         'latence_secondes': round(time.monotonic() - debut, 2), 'page_attendue': page}
                if interface.exception or interface.error or 'resultat' not in interface.session_state:
                    bilan['erreur'] = 'Échec du parcours Streamlit/API ; aucune réponse validée.'
                    bilan['controles_automatiques'] = False
                else:
                    reponse = interface.session_state['resultat']
                    bilan['resultat'] = reponse
                    bilan['contextes_generation'] = list(contextes_modeles)
                    affichage = any(x.value == reponse['reponse'] for x in interface.markdown)
                    rendu_sources = all(any(x.label == f"{c['document']} · page {c['page']} · {c['type']}" for x in interface.expander)
                                        and any(x.value == c['extrait'] for x in interface.text)
                                        for c in reponse['citations'])
                    bilan['affichage_reponse_et_extraits'] = affichage and rendu_sources
                    if page:
                        preuve_citee = any(c['document'] == document and c['page'] == page and preuve in c['extrait'].lower()
                                           for c in reponse['citations'])
                        bilan['extrait_attendu_cite'] = preuve_citee
                        bilan['controles_automatiques'] = affichage and rendu_sources and preuve_citee and reponse.get('brouillon') is None
                        if identifiant == 'pieces':
                            bilan['passage_page_3_transmis_generation'] = verifier_contexte_pieces(contextes_modeles, document)
                            bilan['citations_section_correcte'] = all(correspond_section(c['extrait'], intitules_section(question)) for c in reponse['citations'])
                            bilan['controles_automatiques'] &= bilan['passage_page_3_transmis_generation'] and bilan['citations_section_correcte']
                        if identifiant == 'debit':
                            bilan['ligne_unique_sans_autres_causes'] = verifier_depannage(reponse, document)
                            bilan['controles_automatiques'] &= bilan['ligne_unique_sans_autres_causes']
                    else:
                        prudent = verifier_clarification(reponse)
                        bilan['incertitude_ou_clarification'] = prudent
                        bilan['clarification_affichee'] = any(x.value == reponse.get('clarification') for x in interface.info)
                        bilan['controles_automatiques'] = (affichage and rendu_sources and prudent
                            and bilan['clarification_affichee'] and reponse.get('brouillon') is None)
                rapport['cas'].append(bilan)
                enregistrer()
                print(f"Contrôles automatiques {identifiant} : {bilan['controles_automatiques']}", flush=True)
    rapport['revue_semantique'] = 'À effectuer : comparer chaque réponse et citation au PDF ; les contrôles automatiques ne suffisent pas.'
    enregistrer()
    print(f'Rapport : {sortie}', flush=True)
    if not all(c['controles_automatiques'] for c in rapport['cas']):
        raise SystemExit('Des cas doivent être examinés ; voir le rapport.')


if __name__ == '__main__':
    main()
