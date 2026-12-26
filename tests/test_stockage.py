"""Vrai moteur Qdrant local ; modèles et PostgreSQL simulés pour les tests rapides."""
from types import SimpleNamespace

import pytest
from qdrant_client import QdrantClient, models

import stockage_qdrant as q
from configuration import stockage


def vecteur(taille, axe=0):
    return [float(i == axe) for i in range(taille)]


@pytest.fixture
def moteur(monkeypatch):
    client = QdrantClient(':memory:')
    monkeypatch.setenv('MAINTIDOC_STORAGE', 'qdrant')
    monkeypatch.setattr(q, 'client_qdrant', lambda: client)
    yield client
    client.close()


def enregistrer(document='manuel.pdf', nombre=2, images=True):
    q.enregistrer_document(document, 'sha256-test',
        [(i + 3, 'texte' if i == 0 else 'tableau', f'passage {i}') for i in range(nombre)],
        [vecteur(1024, i) for i in range(nombre)],
        [('figure.jpeg', 5, 'schéma pompe', vecteur(512))] if images else [],
        [vecteur(1024)] if images else [])


def test_reindexation_metadata_filtre_et_nettoyage(moteur):
    enregistrer()
    enregistrer()
    enregistrer('prive.pdf')
    assert moteur.count(q.collection('passages')).count == 4
    assert moteur.count(q.collection('images')).count == 2
    lignes = q.rechercher(vecteur(1024), document='manuel.pdf')
    assert len(lignes) == 2
    assert lignes[0][:4] == ('manuel.pdf', 3, 'texte', 'passage 0')
    points, _ = moteur.scroll(q.collection('passages'), scroll_filter=q.filtre_document('manuel.pdf'))
    assert all(p.payload['version'] == 'sha256-test' for p in points)
    assert q.rechercher(vecteur(1024), document='absent.pdf') == []
    assert q.lister_documents(['manuel.pdf']) == ['manuel.pdf']
    assert q.lister_documents([]) == []
    enregistrer(nombre=1, images=False)
    assert moteur.count(q.collection('passages'), count_filter=q.filtre_document('manuel.pdf')).count == 1
    assert q.rechercher(vecteur(512), document='manuel.pdf', images=True, photo=True) == []
    assert q.lister_documents(['prive.pdf']) == ['prive.pdf']


def test_recherche_images_clip_et_description(moteur):
    enregistrer()
    for photo, taille in ((True, 512), (False, 1024)):
        r = q.rechercher(vecteur(taille), document='manuel.pdf', images=True, photo=photo)
        assert r[0][:4] == ('manuel.pdf', 5, 'figure.jpeg', 'schéma pompe')


def test_dimensions_et_collection_incompatible(moteur):
    with pytest.raises(ValueError, match='Dimensions'):
        q.enregistrer_document('manuel.pdf', 'version', [(1, 'texte', 'test')], [[1.]], [], [])
    assert not moteur.collection_exists(q.collection('passages'))
    moteur.create_collection(q.collection('passages'), vectors_config={'texte': models.VectorParams(size=768, distance=models.Distance.COSINE)})
    with pytest.raises(ValueError, match='incompatible'):
        q.creer_collections()


@pytest.mark.parametrize('mode, modele, entree', [
    ('pgvector', 'nomic-embed-text', 'search_query: question'),
    ('qdrant', 'bge-m3', 'question'),
])
def test_selection_encodeur(monkeypatch, mode, modele, entree):
    from vectorisation import encoder_textes
    monkeypatch.setenv('MAINTIDOC_STORAGE', mode)
    def embed(**kwargs):
        assert kwargs == {'model': modele, 'input': [entree]}
        return SimpleNamespace(embeddings=[[1., 0.]])
    monkeypatch.setattr('vectorisation.ollama.embed', embed)
    assert encoder_textes(['question'], requete=True) == [[1., 0.]]


def test_mode_invalide(monkeypatch):
    monkeypatch.setenv('MAINTIDOC_STORAGE', 'faute')
    with pytest.raises(ValueError):
        stockage()


def test_route_documents_et_acl(client, moteur, monkeypatch):
    enregistrer()
    enregistrer('autre.pdf')
    assert client.get('/documents', headers={'Authorization': 'Bearer test-alice'}).json() == {'documents': ['manuel.pdf']}
    assert client.get('/documents', headers={'Authorization': 'Bearer test-bob'}).json() == {'documents': ['autre.pdf']}
    def interdit(*args, **kwargs):
        raise AssertionError('Aucune recherche avant autorisation')
    monkeypatch.setattr('api.repondre', interdit)
    assert client.post('/ask', headers={'Authorization': 'Bearer test-alice'}, data={'question': 'test', 'document': 'autre.pdf'}).status_code == 403


def test_indexation_qdrant_et_recherche(moteur, tmp_path, monkeypatch):
    import indexer_document as i
    from recherche import chercher_passages
    from recherche_images import chercher_images
    fichier = tmp_path / 'manuel.pdf'
    fichier.write_bytes(b'PDF test')
    monkeypatch.setattr(i, 'lire_document', lambda p: (3,
        [{'page': 3, 'type': 'texte', 'contenu': 'original spare parts'}],
        [{'page': 2, 'nom': 'figure.jpeg', 'donnees': b'image test', 'legende': 'pompe'}]))
    monkeypatch.setattr(i, 'decrire_image', lambda p: 'schéma mécanique')
    monkeypatch.setattr(i, 'encoder_photo', lambda p: vecteur(512))
    monkeypatch.setattr('vectorisation.ollama.embed', lambda **kw: SimpleNamespace(embeddings=[vecteur(1024) for _ in kw['input']]))
    doc, pages, textes, images = i.indexer_document(fichier, 'manuel.pdf')
    assert (pages, textes, images) == (3, 1, 1)
    assert chercher_passages('spare parts', document=doc)[0][:4] == (doc, 3, 'texte', 'original spare parts')
    assert chercher_images(texte='pompe', document=doc)[0][:2] == (doc, 2)
    points, _ = moteur.scroll(q.collection('images'), with_vectors=True)
    assert points[0].vector['image'] == vecteur(512)
    assert points[0].payload['type'] == 'image'
    assert len(points[0].payload['version']) == 64
    i.indexer_document(fichier, 'manuel.pdf')
    assert moteur.count(q.collection('passages')).count == 1


def test_pgvector_indexation_et_recherche(monkeypatch, tmp_path):
    import indexer_document as i
    import recherche as r
    import recherche_images as ri
    monkeypatch.setenv('MAINTIDOC_STORAGE', 'pgvector')
    appels = []
    class Base:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, params):
            appels.append((sql, params))
            return self
        def cursor(self): return self
        def executemany(self, sql, params): appels.append((sql, params))
        def fetchall(self): return [('manuel.pdf', 3, 'texte', 'pièces originales', .1)]
    monkeypatch.setattr(i.psycopg, 'connect', lambda *a, **kw: Base())
    monkeypatch.setattr('vectorisation.ollama.embed', lambda **kw: SimpleNamespace(embeddings=[vecteur(768) for _ in kw['input']]))
    monkeypatch.setattr(i, 'lire_document', lambda p: (3, [{'page': 3, 'type': 'texte', 'contenu': 'pièces originales'}], []))
    fichier = tmp_path / 'manuel.pdf'
    fichier.write_bytes(b'PDF test')
    doc, *_ = i.indexer_document(fichier, 'manuel.pdf')
    insert = next(params for sql, params in appels if 'INSERT INTO passages' in sql)
    assert insert[0][:4] == (doc, 3, 'texte', 'pièces originales')
    assert len(__import__('json').loads(insert[0][4])) == 768
    assert r.chercher_passages('pièces', document=doc)[0][1] == 3
    assert appels[-1][1][1] == doc and 'WHERE document = %s' in appels[-1][0]
    ri.chercher_images(texte='pompe', document=doc)
    assert 'embedding_description' in appels[-1][0]
    assert appels[-1][1][1] == doc
