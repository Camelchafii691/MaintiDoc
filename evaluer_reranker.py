"""Comparer embeddings et reranker préentraîné sur validation, sans fine-tuning."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import time

from evaluer_baseline import (DATASET, SORTIE as BASELINE, PARAMETRES, agreger, cosinus,
    ecrire_rapport, lire_validation, modele_ollama, noter_classement, ndcg, mrr, recall, sha256)
from configuration import stockage
from reranker import INITIAL, INITIAL_REVISION

SORTIE = 'resultats/evaluation-reranker-validation.json'


def lire_baseline(chemin, lignes, info):
    rapport = json.loads(Path(chemin).read_text())
    if rapport.get('dataset') != info or rapport.get('storage') != stockage():
        raise ValueError('Baseline calculée sur un autre dataset ou mode de stockage.')
    modele = modele_ollama()
    if any(rapport.get('embedding', {}).get(k) != v for k,v in modele.items()):
        raise ValueError('Le modèle d’embeddings ou son empreinte a changé.')
    if rapport.get('parameters') != PARAMETRES or len(rapport.get('details', [])) != len(lignes):
        raise ValueError('Paramètres ou questions de baseline incompatibles.')
    for x, detail in zip(lignes,rapport['details'],strict=True):
        try:
            scores = [detail['scores'][c['id']] for c in x['candidates']]
        except KeyError as erreur:
            raise ValueError('Candidats de baseline différents.') from erreur
        if noter_classement(x,scores) != detail:
            raise ValueError('Détails de baseline incohérents avec les questions, candidats ou scores.')
    if agreger(rapport['details']) != rapport.get('metrics'):
        raise ValueError('Métriques de baseline incohérentes.')
    return rapport


def evaluer(dataset=DATASET, baseline=BASELINE):
    from sentence_transformers import CrossEncoder
    import torch
    debut = time.monotonic()
    lignes, info = lire_validation(dataset)
    base = lire_baseline(baseline, lignes, info)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    chargement = time.monotonic()
    modele = CrossEncoder(INITIAL, revision=INITIAL_REVISION, max_length=512, device='cpu',
                          local_files_only=os.getenv('HF_HUB_OFFLINE') == '1')
    modele.model.eval()
    temps_chargement = time.monotonic()-chargement
    details, tailles = [], []
    inference = time.monotonic()
    for x, initial in zip(lignes,base['details'],strict=True):
        par_id = {c['id']:c for c in x['candidates']}
        # Réordonner exactement tous les candidats de la baseline ; aucun ajout,
        # retrait ou changement de texte, et aucune sélection via les labels.
        candidats = [par_id[ident] for ident in initial['ranking']]
        couples = [(x['query'],c['text']) for c in candidats]
        tokens = modele.tokenizer([p[0] for p in couples], [p[1] for p in couples],
                                  truncation=False, padding=False)
        tailles.extend(len(t) for t in tokens['input_ids'])
        scores = modele.predict(couples,batch_size=4,show_progress_bar=False)
        scores_par_id = {c['id']:float(s) for c,s in zip(candidats,scores,strict=True)}
        resultat = noter_classement(x,[scores_par_id[c['id']] for c in x['candidates']])
        details.append(dict(query_id=x['id'], baseline=initial, pretrained=resultat))
    temps_inference = time.monotonic()-inference
    return dict(schema_version=1, date_utc=datetime.now(timezone.utc).isoformat(), dataset=info,
        storage=stockage(), embedding=base['embedding'], baseline_file=str(Path(baseline)),
        baseline_report_sha256=sha256(Path(baseline).read_bytes()),
        baseline_date_utc=base['date_utc'], reranker=dict(name=INITIAL,revision=INITIAL_REVISION,
            fine_tuned=False,training_steps=0,device='cpu',dtype=str(modele.model.dtype),
            max_length=512,batch_size=4,seed=42,torch_threads=4,
            score_semantics='CrossEncoder.predict output; not calibrated probabilities'),
        packages={p:version(p) for p in ('sentence-transformers','transformers','torch','ollama')},
        parameters=PARAMETRES, tokenization=dict(max_pair_tokens=max(tailles),
            pairs=len(tailles),truncated_pairs=sum(t > 512 for t in tailles)),
        metrics={'embeddings':base['metrics'],'pretrained':agreger([d['pretrained'] for d in details])},
        details=details, timings=dict(baseline_seconds=base['elapsed_seconds'],
            pretrained_load_seconds=temps_chargement,pretrained_inference_seconds=temps_inference,
            comparison_seconds=time.monotonic()-debut),
        scope='Same fixed annotated validation pools for both methods. No fine-tuning. Test set not read.')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',default=DATASET)
    p.add_argument('--baseline',default=BASELINE,help='Rapport produit par evaluer_baseline.py')
    p.add_argument('--output',default=SORTIE)
    args = p.parse_args()
    rapport = evaluer(args.dataset,args.baseline)
    ecrire_rapport(args.output,rapport)
    print(json.dumps(rapport['metrics'],indent=2))
