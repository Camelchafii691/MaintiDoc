"""Comparer embeddings, reranker préentraîné et adapté sur des candidats identiques."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import os
from pathlib import Path
import time

from evaluer_baseline import (DATASET, SORTIE as BASELINE, PARAMETRES, agreger, cosinus,
    ecrire_rapport, lire_dataset, lire_validation, modele_ollama, noter_classement, ndcg, mrr, recall, sha256)
from configuration import stockage
from reranker import INITIAL, INITIAL_REVISION

SORTIE = 'resultats/evaluation-reranker-validation.json'
INFERENCE = dict(device='cpu', max_length=512, batch_size=4, seed=42, torch_threads=4)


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


def figer_protocole(chemin, rapport_path, adapted, dataset):
    """Figer après validation, avant toute lecture du test ; aucun écrasement."""
    from entrainer_reranker import MANIFESTE, verifier_modele
    destination = Path(chemin).resolve()
    if not destination.is_relative_to((Path(__file__).resolve().parent/'resultats').resolve()):
        raise ValueError('Le protocole reste local sous resultats/.')
    if destination.exists():
        raise ValueError('Protocole déjà figé : aucun écrasement autorisé.')
    rapport = json.loads(Path(rapport_path).read_text())
    if (rapport['dataset']['split'] != 'validation'
            or set(rapport['metrics']) != {'embeddings', 'pretrained', 'adapted'}):
        raise ValueError('Figer exige la comparaison des trois méthodes sur validation.')
    _, info = lire_validation(dataset)
    modele = verifier_modele(adapted)
    modele_path = Path(adapted).resolve()
    entrainement_sha = sha256((modele_path/MANIFESTE).read_bytes())
    if (rapport['dataset'] != info or rapport['adapted']['model_files'] != modele['model_files']
            or rapport['adapted']['training_manifest_sha256'] != entrainement_sha):
        raise ValueError('La comparaison ne correspond pas au modèle ou aux données actuels.')
    manifeste_path = Path(dataset).with_name('manifest.json')
    manifeste = json.loads(manifeste_path.read_text())
    for split in ('train','validation'):
        if modele['datasets'][split]['sha256'] != manifeste['files'][split+'.jsonl']:
            raise ValueError('Le modèle provient d’une autre version du dataset.')
    protocole = dict(schema_version=1, frozen_at_utc=datetime.now(timezone.utc).isoformat(),
        model_path=str(modele_path), model_files=modele['model_files'],
        training_manifest_sha256=entrainement_sha, training_parameters=modele['parameters'],
        dataset_manifest_path=str(manifeste_path.resolve()),
        dataset_manifest_sha256=sha256(manifeste_path.read_bytes()), dataset_files=manifeste['files'],
        test_path=str(Path(dataset).with_name('test.jsonl').resolve()),
        validation_report_sha256=sha256(Path(rapport_path).read_bytes()),
        storage=rapport['storage'], embedding=rapport['embedding'],
        pretrained={'name':INITIAL, 'revision':INITIAL_REVISION}, inference=INFERENCE,
        ranking_parameters=PARAMETRES,
        policy='Fixed final checkpoint; no model or hyperparameter adjustment after test.')
    ecrire_rapport(destination, protocole)
    return protocole


def verifier_protocole(chemin, dataset, adapted):
    """Contrôler le gel avant d'ouvrir le jeu de test."""
    if not chemin or not adapted:
        raise ValueError('Le test exige un modèle adapté et un protocole figé après validation.')
    from entrainer_reranker import MANIFESTE, verifier_modele
    p = json.loads(Path(chemin).read_text())
    modele_path = Path(adapted).resolve()
    if p['test_path'] != str(Path(dataset).resolve()) or p['model_path'] != str(modele_path):
        raise ValueError('Le test ou le modèle diffère du protocole figé.')
    if p['inference'] != INFERENCE or p['ranking_parameters'] != PARAMETRES or p['pretrained'] != {'name':INITIAL, 'revision':INITIAL_REVISION}:
        raise ValueError('Les paramètres d’évaluation ont changé depuis le gel.')
    modele = verifier_modele(modele_path)
    if (p['model_files'] != modele['model_files'] or p['training_parameters'] != modele['parameters']
            or p['training_manifest_sha256'] != sha256((modele_path/MANIFESTE).read_bytes())):
        raise ValueError('Le modèle ou son entraînement a changé depuis le gel.')
    if sha256(Path(p['dataset_manifest_path']).read_bytes()) != p['dataset_manifest_sha256']:
        raise ValueError('Le manifeste du dataset a changé depuis le gel.')
    if p['storage'] != stockage():
        raise ValueError('Le stockage a changé depuis le gel.')
    # Première ouverture du test, seulement après les contrôles de gel.
    if sha256(Path(dataset).read_bytes()) != p['dataset_files']['test.jsonl']:
        raise ValueError('Le test diffère de son empreinte figée.')
    return p


def classer(modele, lignes, base):
    details, tailles = [], []
    for x, initial in zip(lignes,base['details'],strict=True):
        par_id = {c['id']:c for c in x['candidates']}
        candidats = [par_id[ident] for ident in initial['ranking']]
        couples = [(x['query'],c['text']) for c in candidats]
        tokens = modele.tokenizer([p[0] for p in couples], [p[1] for p in couples],
                                  truncation=False, padding=False)
        tailles.extend(len(t) for t in tokens['input_ids'])
        scores = modele.predict(couples,batch_size=4,show_progress_bar=False)
        scores_par_id = {c['id']:float(s) for c,s in zip(candidats,scores,strict=True)}
        details.append(noter_classement(x,[scores_par_id[c['id']] for c in x['candidates']]))
    return details, dict(max_pair_tokens=max(tailles), pairs=len(tailles),
                        truncated_pairs=sum(t > 512 for t in tailles))


def evaluer(dataset=DATASET, baseline=BASELINE, *, adapted=None, split='validation', protocol=None):
    if split not in {'validation','test'}:
        raise ValueError('Split d’évaluation inconnu.')
    gel = verifier_protocole(protocol, dataset, adapted) if split == 'test' else None
    from sentence_transformers import CrossEncoder
    import torch
    debut = time.monotonic()
    lignes, info = lire_dataset(dataset, split)
    base = lire_baseline(baseline, lignes, info)
    if gel and base['embedding'] != gel['embedding']:
        raise ValueError('Les embeddings ont changé depuis le gel.')
    manifeste_adapte = None
    if adapted:
        from entrainer_reranker import MANIFESTE, verifier_modele
        manifeste_adapte = verifier_modele(adapted)
        if split == 'validation' and manifeste_adapte['datasets']['validation']['sha256'] != info['sha256']:
            raise ValueError('Validation différente de celle suivie à l’entraînement.')
    torch.manual_seed(42)
    torch.set_num_threads(4)
    chargement = time.monotonic()
    modele = CrossEncoder(INITIAL, revision=INITIAL_REVISION, max_length=512, device='cpu',
                          local_files_only=os.getenv('HF_HUB_OFFLINE') == '1')
    modele.model.eval()
    temps_chargement = time.monotonic()-chargement
    inference = time.monotonic()
    pre, tokens = classer(modele, lignes, base)
    temps_inference = time.monotonic()-inference
    rapport = dict(schema_version=2, date_utc=datetime.now(timezone.utc).isoformat(), dataset=info,
        storage=stockage(), embedding=base['embedding'], baseline_file=str(Path(baseline)),
        baseline_report_sha256=sha256(Path(baseline).read_bytes()),
        baseline_date_utc=base['date_utc'], reranker=dict(name=INITIAL,revision=INITIAL_REVISION,
            fine_tuned=False,training_steps=0,device='cpu',dtype=str(modele.model.dtype),
            max_length=512,batch_size=4,seed=42,torch_threads=4,
            score_semantics='CrossEncoder.predict output; not calibrated probabilities'),
        packages={p:version(p) for p in ('sentence-transformers','transformers','torch','ollama')},
        parameters=PARAMETRES, tokenization=tokens,
        metrics={'embeddings':base['metrics'],'pretrained':agreger(pre)},
        details=[dict(query_id=x['query_id'],baseline=x,pretrained=y) for x,y in zip(base['details'],pre,strict=True)],
        timings=dict(baseline_seconds=base['elapsed_seconds'], pretrained_load_seconds=temps_chargement,
                     pretrained_inference_seconds=temps_inference),
        test_set_read=split == 'test',
        scope=f'Same fixed annotated {split} pools; not full-corpus retrieval.')
    if adapted:
        del modele
        chargement = time.monotonic()
        modele = CrossEncoder(str(Path(adapted).resolve()), max_length=512, device='cpu', local_files_only=True)
        modele.model.eval()
        rapport['timings']['adapted_load_seconds'] = time.monotonic()-chargement
        inference = time.monotonic()
        adap, tokens_adapte = classer(modele, lignes, base)
        rapport['timings']['adapted_inference_seconds'] = time.monotonic()-inference
        rapport['metrics']['adapted'] = agreger(adap)
        for detail, resultat in zip(rapport['details'],adap,strict=True):
            detail['adapted'] = resultat
        rapport['adapted'] = dict(path=str(Path(adapted).resolve()), fine_tuned=True,
            training_steps=manifeste_adapte['steps'], demo=manifeste_adapte['demo'],
            training_manifest_sha256=sha256((Path(adapted)/MANIFESTE).read_bytes()),
            model_files=manifeste_adapte['model_files'], inference=INFERENCE, dtype=str(modele.model.dtype),
            tokenization=tokens_adapte)
    rapport['timings']['comparison_seconds'] = time.monotonic()-debut
    if gel:
        rapport['frozen_protocol_sha256'] = sha256(Path(protocol).read_bytes())
        rapport['post_test_policy'] = gel['policy']
    return rapport


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',default=DATASET)
    p.add_argument('--baseline',default=BASELINE,help='Rapport produit par evaluer_baseline.py')
    p.add_argument('--output',default=SORTIE)
    p.add_argument('--adapted',help='Modèle local avec manifeste d’entraînement vérifiable')
    p.add_argument('--split',choices=('validation','test'),default='validation')
    p.add_argument('--protocol',help='Protocole figé requis pour le test')
    p.add_argument('--freeze-protocol',help='Figer après comparaison sur validation, sans ouvrir le test')
    args = p.parse_args()
    if args.freeze_protocol and (args.split != 'validation' or not args.adapted):
        p.error('--freeze-protocol exige --adapted et le split validation.')
    if args.split == 'test' and (args.dataset == DATASET or args.baseline == BASELINE or args.output == SORTIE):
        p.error('Le test exige des chemins explicites --dataset, --baseline et --output.')
    rapport = evaluer(args.dataset,args.baseline,adapted=args.adapted,split=args.split,protocol=args.protocol)
    ecrire_rapport(args.output,rapport)
    if args.freeze_protocol:
        figer_protocole(args.freeze_protocol,args.output,args.adapted,args.dataset)
    print(json.dumps(rapport['metrics'],indent=2))
