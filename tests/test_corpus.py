import hashlib
import json
from pathlib import Path

import httpx
import pymupdf
import pytest

from scripts import preparer_corpus as corpus


@pytest.mark.parametrize('chemin', ['../prive.pdf', '/tmp/prive.pdf', 'documents/../secret.pdf', 'documents/fichier.txt'])
def test_destination_limitee_aux_pdf_du_corpus(tmp_path, chemin):
    with pytest.raises(ValueError):
        corpus.chemin_local(tmp_path, chemin)


def test_destination_document_locale(tmp_path):
    assert corpus.chemin_local(tmp_path, 'documents/pompes/manuel.pdf') == tmp_path/'documents/pompes/manuel.pdf'


def test_pdf_existant_modifie_jamais_ecrase(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, 'RACINE', tmp_path)
    cible = tmp_path/'documents/pompes/manuel.pdf'
    cible.parent.mkdir(parents=True)
    cible.write_bytes(b'contenu local')
    with pytest.raises(ValueError, match='modifié'):
        corpus.telecharger({'id': 'manuel', 'local_path': 'documents/pompes/manuel.pdf'}, 'autre-empreinte')
    assert cible.read_bytes() == b'contenu local'


def test_reponse_html_refusee_sans_fichier(tmp_path, monkeypatch):
    monkeypatch.setattr(corpus, 'RACINE', tmp_path)
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b'<html>erreur</html>')))
    monkeypatch.setattr(corpus.httpx, 'Client', lambda **kwargs: client)
    with pytest.raises(ValueError, match='pas un PDF'):
        corpus.telecharger({'id': 'manuel', 'local_path': 'documents/pompes/manuel.pdf', 'download_url': 'https://fabricant.example/manuel.pdf'})
    assert not (tmp_path/'documents/pompes/manuel.pdf').exists()


def test_pdf_scane_ne_compte_pas_comme_texte(tmp_path):
    cible = tmp_path/'vide.pdf'
    with pymupdf.open() as pdf:
        pdf.new_page()
        pdf.save(cible)
    r = corpus.inspecter(cible)
    assert r['ocr_needed'] is True
    assert r['text_image_table_detected'] is False
    assert r['sha256'] == hashlib.sha256(cible.read_bytes()).hexdigest()


def test_sources_quinze_manuels_distincts_par_famille():
    sources = json.loads((Path(__file__).resolve().parents[1]/'corpus/sources.json').read_text())
    docs = sources['documents']
    assert len(docs) == len({d['id'] for d in docs}) == len({d['download_url'] for d in docs}) == len({d['local_path'] for d in docs}) == 30
    assert {f: sum(d['family'] == f for d in docs) for f in ('pompes', 'compresseurs')} == {'pompes': 15, 'compresseurs': 15}
    assert sources['rights']['redistribution_approved'] is False
    for d in docs:
        assert d['source_page'].startswith('https://') and d['version'] and d['models']
