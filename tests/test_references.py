import unittest
from unittest.mock import patch

import recherche_multimodale as recherche
from pertinence import numero_figure, selectionner_section


def passage(texte, page=1, document="m.pdf", nature="texte"):
    return document, page, nature, texte, .3


class TestReferences(unittest.TestCase):
    def test_numero_exact(self):
        bon = passage("Figure 6 : moteur")
        mauvais = [passage("Figure 60"), passage("Figure 6.2"), passage("Fig. 6a"),
                   passage("Table of contents Figure 6"), passage("Figure 6", nature="image")]
        for question in ("Fig. 6", "figure n° 6", "schéma 6"):
            self.assertEqual(selectionner_section(question, mauvais + [bon]), [bon])

    def test_plusieurs_figures_et_sommaire(self):
        for texte in ("Figure 6 et figure 7", "Figure 2 à 5", "Sommaire figure 5"):
            self.assertIsNone(numero_figure(texte))

    @patch.object(recherche, "chercher_images", side_effect=AssertionError)
    @patch.object(recherche, "chercher_passages")
    def test_recherche_ciblee_isole_le_document(self, chercher, images):
        bon = passage("Fig. 6 : pompe")
        chercher.side_effect = [[passage("Figure 60")], [passage("Figure 6", document="x.pdf"), bon, bon]]
        self.assertEqual(recherche.rechercher("Où est la figure 6 ?", "m.pdf"), [bon])
        self.assertEqual(chercher.call_args.args[0], "Figure 6")

    @patch.object(recherche, "chercher_passages", return_value=[passage("Figure 60", nature="tableau")])
    def test_tableau_sans_figure_demandee(self, chercher):
        self.assertEqual(recherche.rechercher("Tableau associé à la figure 6", "m.pdf"), [])

    def test_commande_distincte_de_la_section(self):
        section = passage("1.5 Spare parts Only use original spare parts.")
        commande = passage("Specify type when re- questing spare parts.", 7)
        liste = [section, commande]
        self.assertEqual(selectionner_section("Commander des pièces de rechange", liste), [commande])
        self.assertEqual(selectionner_section("Selon la section Spare parts ?", liste), [section])

    def test_reference_et_garantie(self):
        numero = passage("Part number or numbers shown in the parts list.")
        garantie = passage("Warranty covers replacement parts.")
        self.assertEqual(selectionner_section("Comment commander des pièces détachées ?", [garantie, numero]), [numero])
