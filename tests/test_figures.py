import unittest
from unittest.mock import patch

import agent_maintenance as agent
import recherche_images as images


class TestFigures(unittest.TestCase):
    def test_page_unique(self):
        self.assertEqual(agent.page_illustration("Décris la figure de la page PDF 4"), 4)
        for texte in ("Décris la figure 2 page 4", "Décris le tableau page 2",
                      "Décris la figure page 2 et 3", "Présente l’image et le ticket page 2",
                      "Décris une figure du manuel", "Décris le schéma page 0"):
            self.assertIsNone(agent.page_illustration(texte), texte)

    @patch.object(agent, "chercher_images")
    def test_document_et_page(self, chercher):
        chercher.return_value = [
            ("autre.pdf", 1, "a", "privé", 0),
            ("m.pdf", 3, "b", "signature", 0),
            ("m.pdf", 1, "c", "deux pompes", 0)]
        rep = agent.presenter_illustration("Décris la figure page 1", "m.pdf", 1)
        self.assertEqual([c.extrait for c in rep.citations], ["deux pompes"])
        self.assertIn("automatique", rep.reponse)
        self.assertNotIn("privé", rep.reponse)
        self.assertEqual(chercher.call_args.kwargs["page"], 1)

    @patch.object(agent, "chercher_images", return_value=[])
    def test_absence(self, chercher):
        rep = agent.presenter_illustration("Décris la figure page 2", "m.pdf", 2)
        self.assertTrue(rep.clarification)
        self.assertFalse(rep.citations)

    @patch.object(images, "encoder_textes", return_value=[[1]])
    @patch.object(images, "stockage", return_value="postgres")
    @patch.object(images.psycopg, "connect")
    def test_sql(self, connect, stockage, encoder):
        execute = connect.return_value.__enter__.return_value.execute
        for page in (None, 4):
            images.chercher_images(texte="figure", document="m.pdf", page=page)
            sql, params = execute.call_args.args
            self.assertEqual("AND page = %s" in sql, page is not None)
            self.assertEqual(params[1:], ("m.pdf", 3) if page is None else ("m.pdf", 4, 3))
