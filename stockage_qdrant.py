"""Stockage BGE-M3/CLIP avec isolation explicite par document versionné."""
import os
from functools import lru_cache
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from configuration import prefixe_qdrant, url_qdrant


@lru_cache(maxsize=4)
def _client(url, cle):
    return QdrantClient(url=url, api_key=cle or None, timeout=30)


def client_qdrant():
    return _client(url_qdrant(), os.getenv("QDRANT_API_KEY", ""))


def collection(type_contenu):
    return f"{prefixe_qdrant()}_{type_contenu}"


def filtre_document(document):
    if not document:
        raise ValueError("Un document précis est obligatoire.")
    return models.Filter(must=[models.FieldCondition(
        key="document", match=models.MatchValue(value=document))])


def creer_collections():
    client = client_qdrant()
    configurations = {
        "passages": {"texte": models.VectorParams(size=1024, distance=models.Distance.COSINE)},
        "images": {
            "texte": models.VectorParams(size=1024, distance=models.Distance.COSINE),
            "image": models.VectorParams(size=512, distance=models.Distance.COSINE),
        },
    }
    for nom, vecteurs in configurations.items():
        cible = collection(nom)
        if not client.collection_exists(cible):
            client.create_collection(cible, vectors_config=vecteurs)
            client.create_payload_index(cible, "document", models.PayloadSchemaType.KEYWORD, wait=True)
        existants = client.get_collection(cible).config.params.vectors
        if (not isinstance(existants, dict) or set(existants) != set(vecteurs)
                or any(existants[nom].size != attendu.size or existants[nom].distance != attendu.distance
                       for nom, attendu in vecteurs.items())):
            raise ValueError(f"Collection {cible} incompatible avec BGE-M3/CLIP ; choisir un autre préfixe.")


def enregistrer_document(document, version, extraits, vecteurs, figures, descriptions):
    # Tout préparer et valider avant de modifier les collections.
    lots = {"passages": [], "images": []}
    for numero, ((page, type_contenu, texte), vecteur) in enumerate(zip(extraits, vecteurs, strict=True)):
        lots["passages"].append(models.PointStruct(
            id=str(uuid5(NAMESPACE_URL, f"{document}/passages/{numero}")),
            vector={"texte": vecteur},
            payload=dict(document=document, version=version, page=page, type=type_contenu, contenu=texte),
        ))
    for numero, ((fichier, page, description, vecteur_image), vecteur) in enumerate(zip(figures, descriptions, strict=True)):
        lots["images"].append(models.PointStruct(
            id=str(uuid5(NAMESPACE_URL, f"{document}/images/{numero}")),
            vector={"texte": vecteur, "image": vecteur_image},
            payload=dict(document=document, version=version, page=page, type="image", fichier=fichier, description=description),
        ))
    for points in lots.values():
        for point in points:
            if len(point.vector["texte"]) != 1024 or ("image" in point.vector and len(point.vector["image"]) != 512):
                raise ValueError("Dimensions attendues : BGE-M3=1024, CLIP=512.")
    creer_collections()
    client = client_qdrant()
    for nom, points in lots.items():
        for debut in range(0, len(points), 64):
            client.upsert(collection(nom), points=points[debut:debut + 64], wait=True)
        # Les identifiants stables écrasent les points existants ; retirer les anciens
        # segments si le découpage ou l'extraction a changé pour le même PDF.
        filtre = filtre_document(document)
        if points:
            filtre.must_not = [models.HasIdCondition(has_id=[p.id for p in points])]
        client.delete(collection(nom), points_selector=models.FilterSelector(filter=filtre), wait=True)


def rechercher(vecteur, *, document, images=False, photo=False, limite=3, tableaux=False, page=None):
    filtre = filtre_document(document)
    if page is not None:
        filtre.must.append(models.FieldCondition(key="page", match=models.MatchValue(value=page)))
    if tableaux:
        filtre.must.append(models.FieldCondition(key="type", match=models.MatchValue(value="tableau")))
    client = client_qdrant()
    cible = collection("images" if images else "passages")
    if not client.collection_exists(cible):
        return []
    points = client.query_points(cible, query=vecteur, using="image" if photo else "texte",
                                 query_filter=filtre, limit=limite, with_payload=True).points
    lignes = []
    for point in points:
        p = point.payload
        if images:
            lignes.append((p["document"], p["page"], p["fichier"], p["description"], 1 - point.score))
        else:
            lignes.append((p["document"], p["page"], p["type"], p["contenu"], 1 - point.score))
    return lignes


def lister_documents(documents_autorises):
    if not documents_autorises:
        return []
    client = client_qdrant()
    filtre = models.Filter(must=[models.FieldCondition(
        key="document", match=models.MatchAny(any=list(documents_autorises)))])
    documents = set()
    for nom in ("passages", "images"):
        cible = collection(nom)
        if not client.collection_exists(cible):
            continue
        offset = None
        while True:
            points, offset = client.scroll(cible, scroll_filter=filtre, offset=offset,
                                           limit=256, with_payload=["document"], with_vectors=False)
            documents.update(p.payload["document"] for p in points)
            if offset is None:
                break
    return sorted(documents)
