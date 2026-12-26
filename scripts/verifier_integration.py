"""Tests réels locaux ; aucun appel Telegram, tickets fictifs de démonstration."""
import json
import os
import time
from pathlib import Path
import httpx

racine = Path(__file__).resolve().parents[1]
utilisateur = json.loads(Path(os.environ['MAINTIDOC_IDENTITIES_FILE']).read_text())['users'][0]
rapport = {'date': '2026-12-19', 'simulation': True, 'checks': []}
with httpx.Client(base_url='http://127.0.0.1:8000', headers={'Authorization':'Bearer '+utilisateur['api_key']}, timeout=600) as c:
    def appel(method, route, **kwargs):
        debut = time.monotonic()
        r = c.request(method, route, **kwargs)
        rapport['checks'].append({'route': route, 'status': r.status_code, 'latency_seconds': time.monotonic()-debut})
        if r.is_error: print("ERREUR", r.text, flush=True)
        r.raise_for_status()
        return r.json()
    doc = next(d for d in appel('GET','/documents')['documents'] if d.startswith('manuel-maintenance'))
    question = 'Selon la section Spare parts, quelles pièces faut-il utiliser ? Cite le manuel et sa page.'
    r = appel('POST','/ask',data={'question':question,'document':doc})
    print('RAG',json.dumps(r,ensure_ascii=False),flush=True)
    assert r['citations'] and any(x['page']==3 for x in r['citations']), r
    assert len(r['reponse']) < 1800 and ('origine' in r['reponse'].lower() or 'original' in r['reponse'].lower()), r
    rapport['rag'] = r
    b = appel('POST','/drafts',json={'equipment_id':'POMPE-01','title':f'TEST intégration : inspection fictive {int(time.time())}','description':'Démonstration technique uniquement, aucun équipement réel concerné.'})
    assert b['status']=='en_attente_validation'
    avant = appel('GET','/equipment/POMPE-01/tickets')
    assert not any(x['title']==b['title'] for x in avant['tickets'])
    a = appel('POST',f"/drafts/{b['id']}/approve",json={'revision':b['revision'],'confirmed':True})
    assert a['status']=='cree'
    bis = appel('POST',f"/drafts/{b['id']}/approve",json={'revision':b['revision'],'confirmed':True})
    assert bis['ticket_id']==a['ticket_id']
    rapport['ticket']={'status':a['status'],'idempotent':True,'approval_test':'action humaine simulée par le test, service fictif'}
sortie=racine/'docs'/'verification-integration.json'
sortie.write_text(json.dumps(rapport,ensure_ascii=False,indent=2))
print('INTÉGRATION VALIDÉE',flush=True)
