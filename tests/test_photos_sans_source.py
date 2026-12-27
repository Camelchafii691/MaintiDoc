from io import BytesIO

import pytest
from PIL import Image

import agent_maintenance as agent


@pytest.mark.parametrize('question', [
    'Peux-tu identifier cet équipement ? Si les informations sont insuffisantes, demande des précisions.',
    'Décris la photo et retrouve les références sans garantir de diagnostic.',
    'Cette imprimante est-elle en bon état ?',
    'Que vérifier si la pompe démarre sans débiter de liquide ?',
    'Modèle HP-LaserJet : identifie cet équipement.',
    'Modèle inconnu : quelles pièces utiliser ?',
])
def test_photo_non_identifiee_ne_cite_pas_le_pdf_selectionne(identites, monkeypatch, question):
    def interdit(*args, **kwargs):
        raise AssertionError('Une sélection de PDF ne justifie ni observation, ni recherche, ni diagnostic.')

    for fonction in ('analyser_photo', 'rechercher', 'ChatOllama', 'create_agent', 'demarrer'):
        monkeypatch.setattr(agent, fonction, interdit)
    resultat = agent.repondre(question, 'manuel.pdf', 'test-alice', photo=b'photo')
    assert not resultat.citations and not resultat.outils and resultat.brouillon is None
    assert resultat.incertitudes
    assert 'correspondance' in resultat.reponse
    assert 'bon état' not in resultat.reponse
    assert all(mot in resultat.clarification for mot in ('fabricant', 'modèle', 'plaque', 'manuel'))


def test_photo_sans_source_ne_contourne_pas_les_autorisations(identites, monkeypatch):
    def interdit(*args, **kwargs):
        raise AssertionError('Une photo non autorisée ne doit pas être analysée.')
    monkeypatch.setattr(agent, 'analyser_photo', interdit)
    with pytest.raises(PermissionError):
        agent.repondre('Identifie cette photo.', 'autre.pdf', 'test-alice', photo=b'photo')


def test_photo_modele_confirme_sans_passage_demande_precision(identites, monkeypatch):
    observations, recherches = [], []
    monkeypatch.setattr(agent, 'analyser_photo', lambda photo: observations.append(photo) or 'A pump.')
    monkeypatch.setattr(agent, 'rechercher', lambda *args, **kwargs: recherches.append(kwargs) or [])
    def interdit(*args, **kwargs):
        raise AssertionError('Aucune génération documentaire sans source applicable.')
    monkeypatch.setattr(agent, 'ChatOllama', interdit)
    resultat = agent.repondre('Modèle manuel : que montre cette pièce ?', 'manuel.pdf',
                             'test-alice', photo=b'photo')
    assert observations and recherches and recherches[0]['photo'] is not None
    assert resultat.clarification and resultat.incertitudes and not resultat.citations
    assert resultat.outils == ['analyse_photo', 'recherche_documentaire']


def test_api_photo_inconnue_retourne_clarification_sans_citations(client):
    image = BytesIO()
    Image.new('RGB', (8, 8)).save(image, format='PNG')
    reponse = client.post('/ask', headers={'Authorization': 'Bearer test-alice'},
        data={'question': 'Peux-tu identifier cet équipement ?', 'document': 'manuel.pdf'},
        files={'photo': ('photo.png', image.getvalue(), 'image/png')})
    assert reponse.status_code == 200
    resultat = reponse.json()
    assert resultat['citations'] == [] and resultat['brouillon'] is None
    assert 'plaque' in resultat['clarification'] and resultat['incertitudes']
