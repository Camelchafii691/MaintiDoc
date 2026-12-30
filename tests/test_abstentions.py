import unittest
from unittest.mock import patch

import agent_maintenance as agent


def source(texte, nature="texte"):
    return agent.Citation(document="m.pdf", page=1, type=nature, extrait=texte)


class TestAbstentions(unittest.TestCase):
    def test_code_exact(self):
        for demande in ("Code erreur AB-42", "Code d’erreur AB-42", "Error code: AB-42"):
            for voisin in ("AB-420", "XAB-42", "AB-42-7"):
                rep = agent.verifier_preuve(demande, [source(voisin)], [])
                self.assertTrue(rep.clarification)
                self.assertFalse(rep.citations)
            self.assertIsNone(agent.verifier_preuve(demande, [source("AB-42 : signal", "tableau")], []))

    def test_prix(self):
        for montant in ("125 €", "USD 250", "€ 10", "3,50 euros"):
            self.assertIsNone(agent.verifier_preuve("Quel prix ?", [source(montant)], []))
        rep = agent.verifier_preuve("Quel prix ?", [source("édition 2026"), source("125 €", "image")], [])
        self.assertFalse(rep.citations)
        self.assertTrue(rep.clarification)

    def test_parcours_non_concernes(self):
        for q in ("Le code d’identification est-il obligatoire ?", "Historique du code erreur AC9",
                  "Prépare un ticket pour le code erreur AC9", "Présente les pièces de rechange"):
            self.assertIsNone(agent.verifier_preuve(q, [], []))

    @patch.object(agent, "authentifier")
    @patch.object(agent, "rechercher", return_value=[])
    def test_voyant(self, recherche, authentifier):
        rep = agent.repondre("Voyant orange Goulds e-HM", "Goulds-e-HM.pdf", "test")
        self.assertIn("clignotant", rep.clarification)
        self.assertNotIn("modèle", rep.clarification)
        self.assertFalse(rep.citations)
        inconnu = agent.repondre("Voyant orange", "Goulds-e-HM.pdf", "test")
        self.assertIn("modèle", inconnu.clarification)
        recherche.assert_called_once()

    @patch.object(agent, "ChatOllama", side_effect=AssertionError)
    @patch.object(agent, "authentifier")
    @patch.object(agent, "rechercher", return_value=[("m.pdf", 1, "texte", "sans rapport", 0)])
    def test_aucune_generation_sans_preuve(self, recherche, authentifier, modele):
        for q in ("Que signifie le code défaut E94 ?", "Quel est le prix ?"):
            rep = agent.repondre(q, "m.pdf", "test")
            self.assertFalse(rep.citations)
            self.assertTrue(rep.clarification)
            self.assertEqual(rep.outils, ["recherche_documentaire"])
