import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest


@pytest.fixture
def identites(tmp_path, monkeypatch):
    fichier = tmp_path/'identities.json'
    permissions = ['documents:read', 'documents:upload', 'history:read', 'tickets:read', 'tickets:prepare', 'tickets:approve']
    fichier.write_text(json.dumps({'users': [
        {'id': 'alice', 'api_key': 'test-alice', 'documents': ['manuel.pdf'], 'equipment_ids': ['POMPE-01'], 'permissions': permissions},
        {'id': 'bob', 'api_key': 'test-bob', 'documents': ['autre.pdf'], 'equipment_ids': ['COMPRESSEUR-01'], 'permissions': permissions},
        {'id': 'lecteur', 'api_key': 'test-lecteur', 'documents': ['manuel.pdf'], 'equipment_ids': ['POMPE-01'], 'permissions': ['documents:read', 'history:read', 'tickets:read']}
    ]}))
    monkeypatch.setenv('MAINTIDOC_IDENTITIES_FILE', str(fichier))
    monkeypatch.setenv('MAINTIDOC_DATA_DIR', str(tmp_path/'data'))
    return fichier


@pytest.fixture
def client(identites):
    from fastapi.testclient import TestClient
    from api import app, file_appels
    file_appels.clear()
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def mcp_local(monkeypatch):
    from autorisations import authentifier
    import tickets_persistants as t
    def appel(nom, jeton, **kwargs):
        u = authentifier(jeton)
        if nom == 'get_equipment_history':
            return t.historique(u, kwargs['equipment_id'])
        if nom == 'get_open_tickets':
            return t.tickets_ouverts(u, kwargs['equipment_id'])
        return t.creer_ticket_approuve(u, **kwargs)
    monkeypatch.setattr('workflow.consulter', appel)
    return appel
