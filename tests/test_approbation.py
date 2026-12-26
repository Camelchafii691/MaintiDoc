import pytest
from autorisations import authentifier
import tickets_persistants as t
from workflow import demarrer, reprendre

CONTENU = {'equipment_id': 'POMPE-01', 'title': 'Contrôle du voyant', 'description': 'Voyant orange observé, inspection demandée.'}


def test_interruption_et_reprise_persistante(identites, mcp_local):
    b = demarrer('test-alice', CONTENU)
    u = authentifier('test-alice')
    assert b['status'] == 'en_attente_validation'
    assert t.tickets_ouverts(u, 'POMPE-01')['tickets'] == []
    assert 'approval_token' not in b
    # Chaque appel reconstruit le graphe depuis le checkpoint SQLite.
    r = reprendre('test-alice', b['id'], b['revision'], confirmer=True)
    assert r['status'] == 'cree'
    assert reprendre('test-alice', b['id'], b['revision'], confirmer=True)['ticket_id'] == r['ticket_id']
    assert len(t.tickets_ouverts(u, 'POMPE-01')['tickets']) == 1


def test_refus_sans_approbation(identites):
    u = authentifier('test-alice')
    t.creer_brouillon(u, CONTENU)
    with pytest.raises(PermissionError):
        t.creer_ticket_approuve(u, **CONTENU, approval_token='aucune-approbation')


@pytest.mark.parametrize('champ,valeur', [('title', 'Titre changé'), ('description', 'Autre constat'), ('equipment_id', 'COMPRESSEUR-01')])
def test_contenu_exact(identites, champ, valeur):
    u = authentifier('test-alice')
    b = t.creer_brouillon(u, CONTENU)
    jeton = t.approuver(u, b['id'], b['revision'])
    with pytest.raises(PermissionError):
        t.creer_ticket_approuve(u, **{**CONTENU, champ: valeur}, approval_token=jeton)


def test_mauvais_utilisateur_et_revision(identites, mcp_local):
    b = demarrer('test-alice', CONTENU)
    with pytest.raises(PermissionError):
        reprendre('test-bob', b['id'], b['revision'], confirmer=True)
    with pytest.raises(ValueError):
        reprendre('test-alice', b['id'], 'autre-revision', confirmer=True)


def test_annulation_et_expiration(identites, mcp_local):
    u = authentifier('test-alice')
    b = demarrer('test-alice', CONTENU)
    assert reprendre('test-alice', b['id'])['status'] == 'annule'
    with pytest.raises(ValueError):
        reprendre('test-alice', b['id'], b['revision'], confirmer=True)
    b2 = t.creer_brouillon(u, CONTENU)
    with t.ouvrir_base() as base:
        base.execute('UPDATE drafts SET expires=0 WHERE id=?', (b2['id'],))
    with pytest.raises(ValueError):
        t.approuver(u, b2['id'], b2['revision'])


def test_titres_dupliques(identites, mcp_local):
    for _ in range(2):
        b = demarrer('test-alice', CONTENU)
        reprendre('test-alice', b['id'], b['revision'], confirmer=True)
    assert len(t.tickets_ouverts(authentifier('test-alice'), 'POMPE-01')['tickets']) == 1


def test_api_approbation_explicite(client, mcp_local):
    h = {'Authorization': 'Bearer test-alice'}
    b = client.post('/drafts', headers=h, json=CONTENU).json()
    assert client.post(f"/drafts/{b['id']}/approve", headers=h, json={'revision': b['revision'], 'confirmed': False}).status_code == 422
    assert client.post(f"/drafts/{b['id']}/approve", headers={'Authorization': 'Bearer test-bob'}, json={'revision': b['revision'], 'confirmed': True}).status_code == 403
    assert client.post(f"/drafts/{b['id']}/approve", headers=h, json={'revision': b['revision'], 'confirmed': True}).json()['status'] == 'cree'


def test_lecteur_ne_prepare_pas(client):
    assert client.post('/drafts', headers={'Authorization': 'Bearer test-lecteur'}, json=CONTENU).status_code == 403


@pytest.mark.parametrize('confirmation', [1, 'true', False, None])
def test_confirmation_non_booleenne_refusee(client, confirmation):
    assert client.post('/drafts/inconnu/approve', headers={'Authorization': 'Bearer test-alice'},
        json={'revision': 'r1', 'confirmed': confirmation}).status_code == 422
