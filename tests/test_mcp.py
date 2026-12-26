import asyncio
import pytest
from client_mcp import appeler_outil
from autorisations import authentifier
import tickets_persistants as t


def test_mcp_reel_historique_et_creation(identites):
    r = asyncio.run(appeler_outil('get_equipment_history', 'test-alice', equipment_id='POMPE-01'))
    assert r['simulation'] and r['interventions']
    u = authentifier('test-alice')
    c = {'equipment_id': 'POMPE-01', 'title': 'Inspection MCP', 'description': 'Demande fictive de contrôle local.'}
    with pytest.raises(ValueError):
        asyncio.run(appeler_outil('create_ticket', 'test-alice', **c, approval_token='absent'))
    b = t.creer_brouillon(u, c)
    jeton = t.approuver(u, b['id'], b['revision'])
    r = asyncio.run(appeler_outil('create_ticket', 'test-alice', **c, approval_token=jeton))
    assert r['status'] == 'cree'
    r2 = asyncio.run(appeler_outil('create_ticket', 'test-alice', **c, approval_token=jeton))
    assert r == r2


def test_serveur_mcp_verifie_acl(identites, monkeypatch):
    from mcp import Client
    from serveur_mcp import serveur
    monkeypatch.setenv('MAINTIDOC_MCP_TOKEN', 'test-bob')
    async def scenario():
        async with Client(serveur) as c:
            r = await c.call_tool('get_equipment_history', {'equipment_id': 'POMPE-01'})
            assert r.is_error
    asyncio.run(scenario())
