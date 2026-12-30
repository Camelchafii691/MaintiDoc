from types import SimpleNamespace
from pathlib import Path
import json

import pytest

from lecture_document import extraire_lignes, lire_document
from indexer_document import preparer_extraits


class TableauPression:
    header = SimpleNamespace(external=False, names=['Seal Code', '1HM, 3HM', None, '5HM'])
    def extract(self):
        return [self.header.names, [None, '2-6 Stages', '7+ Stages', 'All Stages'],
                ['BQE', '147PSI at 248F', '235PSI at 248F', '235PSI at 248F']]


def test_tableau_general_conserve_en_tetes_et_sous_en_tetes_ensemble():
    passages = extraire_lignes(TableauPression(), 'manuel.pdf', 4,
        contexte='3.2 Application limits\nTable 1: Pressure and temperature limits')
    assert len(passages) == 1
    contenu = passages[0]['contenu']
    for attendu in ('Application limits', 'Pressure and temperature limits', 'Seal Code', '1HM, 3HM', '2-6 Stages', '7+ Stages', 'BQE', '147PSI', 'Document : manuel.pdf', 'Page PDF : 4'):
        assert attendu in contenu
    assert 'symptome' not in passages[0]
    extraits = preparer_extraits(passages, 'manuel-version.pdf')
    assert len(extraits) == 1 and 'Document : manuel-version.pdf' in extraits[0][2]


def test_en_tetes_externes_ne_sont_pas_perdus():
    tableau = TableauPression()
    tableau.header = SimpleNamespace(external=True, names=['Pressure', 'Temperature'])
    passage = extraire_lignes(tableau, 'manuel.pdf', 4)[0]
    assert 'En-têtes externes : Pressure | Temperature' in passage['contenu']


def test_vrai_tableau_pression_garde_titre_et_matrice():
    fichier = Path(__file__).resolve().parents[1] / 'documents/manuel-maintenance-Goulds-e-HM.pdf'
    _, passages, _ = lire_document(fichier)
    pression = [p for p in passages if p['page'] == 4 and p['type'] == 'tableau' and '2-6 Stages' in p['contenu']]
    assert len(pression) == 1
    assert 'Table 1: Pressure and temperature limits' in pression[0]['contenu']
    assert 'Seal Code' in pression[0]['contenu'] and '235PSI' in pression[0]['contenu']
    assert not any(p['contenu'].startswith('2-6 Stages') for p in passages)


QUESTION = 'Selon la section Spare parts, quelles pièces faut-il utiliser ?'
PIECES = ('manuel.pdf', 3, 'texte', '1.5 Spare parts WARNING: Only use original spare parts to replace worn components.', .4)
PRESSION = ('manuel.pdf', 4, 'tableau', extraire_lignes(TableauPression(), 'manuel.pdf', 4, contexte='Pressure and temperature limits')[0]['contenu'], .01)


@pytest.mark.parametrize('question', [
    'Présente un tableau du manuel et ses colonnes.',
    'À la page 7 du PDF, quelles colonnes peux-tu lire dans le tableau ?',
    'Describe the tables in this manual.',
])
def test_demande_tableau_conserve_tableaux_sans_fusion_images(monkeypatch, question):
    import recherche_multimodale as r
    monkeypatch.setattr(r, 'chercher_passages', lambda *args, **kwargs: [PIECES, PRESSION, PRESSION])
    def images_interdites(**kwargs):
        pytest.fail('Les images ne doivent pas concurrencer une demande de tableau.')
    monkeypatch.setattr(r, 'chercher_images', images_interdites)
    monkeypatch.setattr(r, 'reclasser_passages', lambda question, passages, **kwargs: passages)
    assert r.rechercher(question, 'manuel.pdf') == [PRESSION]


def test_recherche_pieces_exclut_pression_mieux_classee(monkeypatch):
    import recherche_multimodale as r
    monkeypatch.setenv('MAINTIDOC_RERANKER', 'none')
    requetes = []
    def chercher(question, **kwargs):
        requetes.append(question)
        return [PRESSION] if question == QUESTION else [PRESSION, PIECES]
    monkeypatch.setattr(r, 'chercher_passages', chercher)
    resultats = r.rechercher(QUESTION, 'manuel.pdf')
    assert PIECES in resultats and PRESSION not in resultats
    assert 'spare parts' in requetes


def test_presentation_tableau_ne_confond_pas_libelle_et_titre(identites, monkeypatch):
    import agent_maintenance as a
    ligne = ('manuel.pdf', 7, 'tableau', 'Symptôme : débit réduit.\nCauses et solutions : exemple.', .1)
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: [ligne])
    result = a.repondre('À la page 7, quelles colonnes du tableau sont visibles ?', 'manuel.pdf', 'test-alice')
    assert 'Titre absent' in result.reponse
    assert 'Libellés visibles' in result.reponse
    assert result.citations[0].page == 7


def test_tableau_absent_des_premiers_candidats_declenche_filtre(monkeypatch):
    import recherche_multimodale as r
    appels = []
    def chercher(question, **kwargs):
        appels.append(kwargs)
        return [PRESSION] if kwargs.get('tableaux') else [PIECES]
    monkeypatch.setattr(r, 'chercher_passages', chercher)
    monkeypatch.setattr(r, 'reclasser_passages', lambda question, passages, **kwargs: passages)
    assert r.rechercher('Présente un tableau et ses colonnes.', 'manuel.pdf') == [PRESSION]
    assert appels[-1]['tableaux'] is True


def test_presentation_tableau_respecte_page_demandee(monkeypatch):
    import agent_maintenance as a
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: [PRESSION])
    result = a.presenter_tableau('Présente le tableau de la page 7.', 'manuel.pdf')
    assert not result.citations and result.clarification


def test_presentation_tableau_conserve_titre_explicite(monkeypatch):
    import agent_maintenance as a
    contenu = 'Contexte : Table 1: Pressure and temperature limits\nSeal Code | 1HM\nBQE | 147PSI'
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: [('manuel.pdf', 4, 'tableau', contenu, .1)])
    result = a.presenter_tableau('Présente un tableau et ses colonnes.', 'manuel.pdf')
    assert 'Titre explicite : Table 1: Pressure and temperature limits' in result.reponse
    assert 'Seal Code | 1HM' in result.reponse


@pytest.mark.parametrize('sortie_incorrecte', [False, True])
@pytest.mark.parametrize('avec_photo', [False, True])
def test_generation_pieces_recoit_instruction_et_aucune_pression(identites, monkeypatch, sortie_incorrecte, avec_photo):
    import agent_maintenance as a
    from schemas import GenerationDocumentaire
    from langchain_core.messages import AIMessage
    contextes = []
    class Formateur:
        def invoke(self, messages):
            contexte = json.loads(messages[1]['content'].split('\n/no_think')[0])['sources_disponibles']
            contextes.append(contexte)
            assert any(s['page'] == 3 and 'Only use original spare parts' in s['extrait'] for s in contexte)
            assert all('147PSI' not in s['extrait'] and s['page'] != 4 for s in contexte)
            return GenerationDocumentaire(reponse='Utiliser les pièces originales.', sources=[2] if sortie_incorrecte else [1])
    class Modele:
        def with_structured_output(self, *args, **kw): return Formateur()
    class Agent:
        def invoke(self, contexte, **kw):
            assert 'Only use original spare parts' in str(contexte)
            assert '147PSI' not in str(contexte)
            return {'messages': [AIMessage(content='Réponse intermédiaire ignorée')]}
    monkeypatch.setattr(a, 'ChatOllama', lambda **kw: Modele())
    monkeypatch.setattr(a, 'create_agent', lambda **kw: Agent())
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [PRESSION, PIECES])
    monkeypatch.setattr(a, 'analyser_photo', lambda photo: 'section Pressure and temperature limits')
    # Une photo exige désormais que l'utilisateur identifie le modèle associé
    # au PDF ; la sélection de section reste le sujet de ce test.
    question = 'Modèle manuel : quelles pièces de rechange utiliser ?' if avec_photo else QUESTION
    r = a.repondre(question, 'manuel.pdf', 'test-alice', photo=b'image' if avec_photo else None)
    assert contextes
    if sortie_incorrecte:
        assert r.clarification and not r.citations
    else:
        assert len(r.citations) == 1 and r.citations[0].page == 3


def test_validation_ne_valide_pas_pression_meme_avec_instruction_page_3():
    from scripts.valider_rag import verifier_contexte_pieces
    bon = {'document':'manuel.pdf', 'page':3, 'extrait':PIECES[3]}
    mauvais = {'document':'manuel.pdf', 'page':4, 'extrait':PRESSION[3]}
    assert verifier_contexte_pieces([[bon]], 'manuel.pdf')
    assert not verifier_contexte_pieces([[mauvais]], 'manuel.pdf')
    assert not verifier_contexte_pieces([[bon, mauvais]], 'manuel.pdf')


def test_mention_incidente_de_pieces_au_sav_ne_remplace_pas_section():
    from pertinence import selectionner_section
    renvoi = ('manuel.pdf', 7, 'texte', 'Always specify the exact pump type when requesting spare parts from Sales and Service.', .01)
    assert selectionner_section(QUESTION, [renvoi, PIECES, PRESSION]) == [PIECES]
