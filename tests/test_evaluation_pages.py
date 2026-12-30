import unittest

from scripts.evaluer_pages import classer_pages


class TestClassementPages(unittest.TestCase):
    def test_meilleur_extrait_et_pages_distinctes(self):
        extraits = [(3, 'texte', ''), (2, 'texte', ''), (3, 'tableau', '')]
        self.assertEqual(classer_pages(extraits, [[0, 1], [10, 10], [1, 0]], [1, 0]), [3, 2])

    def test_egalite_et_page_absente(self):
        extraits = [(4, 'texte', ''), (1, 'texte', '')]
        self.assertEqual(classer_pages(extraits, [[1, 0], [2, 0]], [1, 0]), [1, 4])
        self.assertEqual(classer_pages([], [], [1, 0]), [])

    def test_vecteurs_incompatibles(self):
        for vecteurs in ([], [[1]], [[float('nan'), 0]]):
            with self.assertRaises(ValueError):
                classer_pages([(1, 'texte', '')], vecteurs, [1, 0])
