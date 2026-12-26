from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_parcours_streamlit_et_brouillon(monkeypatch):
    b = {'id': 'demo123', 'revision': 'r1', 'equipment_id': 'POMPE-01',
         'title': 'Inspection', 'description': 'Un constat à examiner.', 'status': 'en_attente_validation'}
    appels = []
    def api(method, route, jeton, **kwargs):
        appels.append((method, route))
        if route == '/me':
            return {'id': 'alice', 'equipment_ids': ['POMPE-01']}
        if route == '/documents':
            return {'documents': ['manuel.pdf']}
        if route == '/ask':
            return {'reponse': 'Voir la procédure.', 'citations': [{'document': 'manuel.pdf', 'page': 3, 'type': 'texte', 'extrait': 'Texte source'}],
                    'incertitudes': [], 'clarification': None, 'outils': ['recherche_documentaire'], 'brouillon': b}
        if route.endswith('/approve'):
            assert kwargs['json'] == {'revision': 'r1', 'confirmed': True}
            return {**b, 'status': 'cree'}
        raise AssertionError(route)
    monkeypatch.setattr('client_api.appeler', api)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py')).run()
    assert not app.exception
    app.text_input[0].set_value('test').run()
    app.text_area[0].set_value('Consulte le manuel et prépare un brouillon.')
    next(x for x in app.button if x.label == 'Rechercher').click().run()
    assert not app.exception
    approuver = next(x for x in app.button if x.label == 'Approuver et créer')
    assert approuver.disabled
    app.checkbox[0].check().run()
    next(x for x in app.button if x.label == 'Approuver et créer').click().run()
    assert not app.exception and ('POST', '/drafts/demo123/approve') in appels
