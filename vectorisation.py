"""Même encodeur à l'indexation et à la recherche pour chaque stockage."""
import ollama

from configuration import modele_embedding, stockage


def encoder_textes(textes, *, requete=False):
    vecteurs = []
    prefixe = ""
    if stockage() == "pgvector":
        prefixe = "search_query: " if requete else "search_document: "
    for debut in range(0, len(textes), 16):
        reponse = ollama.embed(
            model=modele_embedding(),
            input=[prefixe + texte for texte in textes[debut:debut + 16]],
        )
        vecteurs.extend(reponse.embeddings)
    if len(vecteurs) != len(textes):
        raise ValueError("Nombre d'embeddings incohérent.")
    return vecteurs
