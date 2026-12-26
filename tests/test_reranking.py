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
