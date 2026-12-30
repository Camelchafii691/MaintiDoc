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


class TestVocabulaire(unittest.TestCase):
    def test_variantes_et_idempotence(self):
        from pertinence import enrichir_requete
        for mot in ("autoamorçante", "auto-amorçage", "AUTO AMORÇANTS"):
            enrichie = enrichir_requete(mot)
            self.assertEqual(enrichie, mot + " self priming")
            self.assertEqual(enrichir_requete(enrichie), enrichie)

    def test_terme_isole_et_sommaire(self):
        from pertinence import prioriser_termes, enrichir_requete
        passages = [("m", 2, "texte", "autre", .2), ("m", 1, "texte", "Cleaning", .3)]
        self.assertEqual(prioriser_termes("nettoyage", passages), passages)
        self.assertEqual(enrichir_requete("Sommaire nettoyage"), "Sommaire nettoyage")
        passages.append(("m", 3, "texte", "Table of contents: self priming", .4))
        self.assertEqual(prioriser_termes("auto-amorçante", passages), passages)

    def test_priorite_et_distances(self):
        from pertinence import prioriser_termes
        passages = [("m", 3, "texte", "design", .1), ("m", 4, "texte", "non-self priming", .3)]
        self.assertEqual(prioriser_termes("autoamorçante", passages), passages[::-1])
        self.assertEqual(classer_pages([p[1:4] for p in passages], [[1, 0], [1, 1]], [1, 0],
                                      requete="autoamorçante"), [4, 3])
