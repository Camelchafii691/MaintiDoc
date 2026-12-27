import pytest
from evaluer_reranker import ndcg, mrr
from recherche_multimodale import fusionner


def test_metriques():
    assert ndcg([1, 0, 0]) == 1
    assert ndcg([0, 1, 0]) == pytest.approx(1/1.584962500721156)
    assert mrr([0, 1, 0]) == .5
    assert ndcg([0, 0]) == mrr([0, 0]) == 0


def test_fusion_dedoublonne_et_recompense_sources():
    a = ('manuel.pdf', 1, 'texte', 'Passage A', .1)
    b = ('manuel.pdf', 2, 'texte', 'Passage B', .2)
    assert fusionner([[a, b], [b]]) == [b, a]


def test_fusion_conserve_instruction_apres_sommaire_et_figures(monkeypatch):
    import recherche_multimodale as r
    monkeypatch.setenv('MAINTIDOC_RERANKER', 'none')
    textes = [('manuel.pdf', page, 'texte', texte, .1 + i / 100)
              for i, (page, texte) in enumerate([
                  (3, 'Introduction'), (2, 'Sommaire'), (2, 'Table des sections'),
                  (1, 'Couverture'), (3, 'Only use original spare parts')])]
    images = [('manuel.pdf', n, f'figure-{n}.jpg', f'Description {n}', .2) for n in range(1, 4)]
    monkeypatch.setattr(r, 'chercher_passages', lambda *a, **kw: textes)
    monkeypatch.setattr(r, 'chercher_images', lambda *a, **kw: images)
    assert textes[-1] in r.rechercher('Quelles pièces utiliser ?', 'manuel.pdf')


@pytest.mark.parametrize('question, sommaire_attendu', [
    ('Selon la section Spare parts, quelles pièces utiliser ?', False),
    ('Que contient le sommaire ?', True),
])
def test_sommaire_ne_remplace_pas_la_section_technique(monkeypatch, question, sommaire_attendu):
    import recherche_multimodale as r
    monkeypatch.setenv('MAINTIDOC_RERANKER', 'none')
    sommaire = ('manuel.pdf', 2, 'tableau', '1.4 Warranty...........2 1.5 Spare parts...........2', .01)
    instruction = ('manuel.pdf', 3, 'texte', 'Only use original spare parts.', .3)
    monkeypatch.setattr(r, 'chercher_passages', lambda *a, **kw: [sommaire, instruction])
    monkeypatch.setattr(r, 'chercher_images', lambda *a, **kw: [])
    resultats = r.rechercher(question, 'manuel.pdf')
    assert instruction in resultats
    assert (sommaire in resultats) == sommaire_attendu
