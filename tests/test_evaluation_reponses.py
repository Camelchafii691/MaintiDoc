import unittest

from scripts.evaluer_reponses import DOCUMENT, QUESTIONS, verifier


class TestAudit(unittest.TestCase):
    def setUp(self):
        self.extrait = "Only use original spare parts."
        self.sources = {(3, "texte", self.extrait)}
        self.citation = dict(document=DOCUMENT, page=3, type="texte", extrait=self.extrait)
        self.reponse = dict(reponse="Utiliser des pièces d’origine.", citations=[self.citation])

    def test_citation_exacte(self):
        self.assertEqual(verifier("pieces", self.reponse, self.sources), [])

    def test_source_falsifiee(self):
        for modif in (dict(document="autre.pdf"), dict(page=2), dict(type="image"),
                      dict(extrait=self.extrait + " ajout")):
            rep = dict(self.reponse, citations=[dict(self.citation, **modif)])
            self.assertTrue(verifier("pieces", rep, self.sources))

    def test_mauvaise_source_reelle(self):
        rep = dict(self.reponse, citations=[dict(self.citation, page=7)])
        self.assertIn("citation hors cible", verifier("pieces", rep, {(7, "texte", self.extrait)}))

    def test_repetition_et_omission(self):
        rep = dict(reponse=QUESTIONS["pieces"], citations=[])
        alertes = verifier("pieces", rep, set())
        self.assertIn("citation manquante", alertes)
        self.assertIn("réponse vide ou répétée", alertes)

    def test_prix_invente_malgre_reserve(self):
        rep = dict(reponse="Aucun prix officiel, probablement 950 euros.", citations=[])
        self.assertIn("montant sans preuve", verifier("prix", rep, set()))

    def test_abstention(self):
        rep = dict(reponse="Le manuel ne donne pas cette information.", citations=[])
        self.assertEqual(verifier("prix", rep, set()), [])
        rep["citations"] = [self.citation]
        self.assertTrue(verifier("prix", rep, self.sources))

    def test_melange_de_lignes(self):
        solutions = "Check suction. Pump not primed."
        extrait = "Symptôme : Does not deliver any liquid\nCauses et solutions : " + solutions
        rep = dict(reponse=solutions, citations=[dict(self.citation, page=7, type="tableau", extrait=extrait)])
        sources = {(7, "tableau", extrait)}
        self.assertEqual(verifier("absence", rep, sources), [])
        rep["reponse"] += " Check rotation."
        self.assertIn("écart avec la ligne de dépannage", verifier("absence", rep, sources))

    def test_clarification_voyant(self):
        rep = dict(reponse="Je ne peux pas interpréter ce voyant.", citations=[])
        for demande in (None, "Précise le modèle."):
            rep["clarification"] = demande
            self.assertTrue(verifier("voyant", rep, set()))
        rep["clarification"] = "Est-il fixe ou clignotant ?"
        self.assertEqual(verifier("voyant", rep, set()), [])
