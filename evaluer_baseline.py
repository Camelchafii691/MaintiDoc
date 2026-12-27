"""Baseline embeddings sur validation ; accès au test uniquement sur demande explicite."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import time

import ollama

from configuration import modele_embedding, stockage
from vectorisation import encoder_textes

DATASET = 'resultats/datasets/reranker-v1/validation.jsonl'
SORTIE = 'resultats/evaluation-baseline-validation.json'
METRIQUES = ('mrr@10', 'ndcg@10', 'recall@3')
PARAMETRES = {'similarity': 'cosine', 'pool': 'fixed_annotated_candidates_per_query',
              'tie_break': 'candidate_id_ascending', 'mrr_k': 10, 'ndcg_k': 10, 'recall_k': 3}


def sha256(donnees):
    return hashlib.sha256(donnees).hexdigest()


def ndcg(relevances, k=10):
    def dcg(valeurs):
        return sum((2**r-1)/math.log2(i+2) for i, r in enumerate(valeurs[:k]))
    ideal = dcg(sorted(relevances, reverse=True))
    return dcg(relevances)/ideal if ideal else 0.0


def mrr(relevances, k=10):
    return next((1/(i+1) for i, r in enumerate(relevances[:k]) if r > 0), 0.0)


def recall(relevances, k=3):
    total = sum(r > 0 for r in relevances)
    return sum(r > 0 for r in relevances[:k])/total if total else 0.0


def cosinus(a, b):
    if not a or len(a) != len(b) or any(not math.isfinite(v) for v in list(a)+list(b)):
        raise ValueError('Vecteurs vides, de dimensions différentes ou non finis.')
    norme = math.sqrt(sum(x*x for x in a))*math.sqrt(sum(x*x for x in b))
    if norme == 0:
        raise ValueError('Vecteur de norme nulle.')
    return max(-1.0, min(1.0, sum(x*y for x, y in zip(a, b, strict=True))/norme))


def lire_dataset(chemin, split='validation'):
    if split not in {'train', 'validation', 'test'}:
        raise ValueError('Split inconnu.')
    fichier = Path(chemin)
    if fichier.name == 'test.jsonl' and split != 'test':
        raise ValueError('test.jsonl est réservé à la comparaison finale.')
    brut = fichier.read_bytes()
    lignes = [json.loads(l) for l in brut.decode().splitlines() if l.strip()]
    if not lignes:
        raise ValueError('Évaluation vide.')
    ids, questions = set(), set()
    for x in lignes:
        if (x.get('split') != split or x.get('verified') is not True or not x.get('reviewer')
                or not isinstance(x.get('id'), str) or not x['id'].strip()
                or not isinstance(x.get('query'), str) or not x['query'].strip()):
            raise ValueError(f'Chaque question doit appartenir à {split} et être vérifiée avec reviewer.')
        question = ' '.join(x['query'].casefold().split())
        if x['id'] in ids or question in questions:
            raise ValueError('Question ou identifiant dupliqué.')
        ids.add(x['id']); questions.add(question)
        candidats = x.get('candidates', [])
        if (len(candidats) < 2 or not any(c.get('relevance') == 1 for c in candidats)
                or not any(c.get('relevance') == 0 for c in candidats)):
            raise ValueError('Un candidat pertinent et un négatif sont requis.')
        vus = set()
        for c in candidats:
            if (not isinstance(c.get('id'), str) or not c['id'].strip() or c['id'] in vus
                    or not isinstance(c.get('text'), str) or not c['text'].strip()
                    or not isinstance(c.get('document'), str) or not c['document'].strip()
                    or c.get('type') not in {'texte', 'tableau', 'figure'}
                    or type(c.get('page')) is not int or c['page'] < 1
                    or type(c.get('relevance')) is not int or c['relevance'] not in (0, 1)):
                raise ValueError('Candidat invalide ou dupliqué.')
            vus.add(c['id'])
            if c.get('text_sha256') != sha256(c['text'].encode()):
                raise ValueError('Le texte diffère de son empreinte vérifiée.')
    manifeste = fichier.with_name('manifest.json')
    if manifeste.exists():
        m = json.loads(manifeste.read_text())
        if m.get('files', {}).get(fichier.name) != sha256(brut):
            raise ValueError('Le dataset diffère du manifeste de préparation.')
        sources = {v['sha256']: v['split'] for v in m['documents'].values()}
        if any(sources.get(c.get('source_sha256')) != split for x in lignes for c in x['candidates']):
            raise ValueError('Un candidat provient d’un document hors du split demandé.')
    info = dict(path=str(fichier), sha256=sha256(brut), split=split, queries=len(lignes),
        candidate_pairs=sum(len(x['candidates']) for x in lignes),
        candidates_per_query={x['id']:len(x['candidates']) for x in lignes},
        documents=sorted({c['document'] for x in lignes for c in x['candidates']}),
        annotation_review='source_review_by_agent; not an expert human validation')
    return lignes, info


def lire_validation(chemin):
    return lire_dataset(chemin, 'validation')


def modele_ollama():
    nom = modele_embedding()
    canonique = nom if ':' in nom else nom+':latest'
    installe = next((m for m in ollama.list().models if m.model == canonique), None)
    if installe is None:
        raise ValueError(f'Modèle Ollama local absent : {canonique}')
    return dict(name=nom, installed_name=installe.model, digest=installe.digest,
                query_prefix='search_query: ' if stockage() == 'pgvector' else '',
                document_prefix='search_document: ' if stockage() == 'pgvector' else '')


def noter_classement(exemple, scores):
    candidats = exemple['candidates']
    if len(scores) != len(candidats) or any(not math.isfinite(float(s)) for s in scores):
        raise ValueError('Scores manquants ou non finis.')
    ordre = sorted(range(len(candidats)), key=lambda i: (-float(scores[i]), candidats[i]['id']))
    pertinences = [candidats[i]['relevance'] for i in ordre]
    return dict(query_id=exemple['id'], query=exemple['query'],
        candidate_ids=[c['id'] for c in candidats],
        candidate_input_hashes={c['id']:sha256(c['text'].encode()) for c in candidats},
        scores={c['id']:float(s) for c,s in zip(candidats,scores,strict=True)},
        ranking=[candidats[i]['id'] for i in ordre], ranked_relevances=pertinences,
        candidates=[{k:c[k] for k in ('id','document','page','relevance','type')} for c in candidats],
        metrics={'mrr@10':mrr(pertinences,10), 'ndcg@10':ndcg(pertinences,10), 'recall@3':recall(pertinences,3)})


def agreger(details):
    if not details:
        raise ValueError('Aucun résultat à agréger.')
    return {m:sum(x['metrics'][m] for x in details)/len(details) for m in METRIQUES}


def evaluer(dataset=DATASET, *, split='validation'):
    if split not in {'validation', 'test'}:
        raise ValueError('Évaluation réservée à validation ou test.')
    debut = time.monotonic()
    lignes, info = lire_dataset(dataset, split)
    modele = modele_ollama()
    textes = list(dict.fromkeys(c['text'] for x in lignes for c in x['candidates']))
    vquestions = encoder_textes([x['query'] for x in lignes], requete=True)
    vpassages = encoder_textes(textes)
    dimension = 1024 if stockage() == 'qdrant' else 768
    if any(len(v) != dimension for v in vquestions+vpassages):
        raise ValueError('Dimensions incompatibles avec le stockage configuré.')
    modele['dimensions'] = dimension
    vecteurs = dict(zip(textes, vpassages, strict=True))
    details = [noter_classement(x,[cosinus(vq,vecteurs[c['text']]) for c in x['candidates']])
               for x,vq in zip(lignes,vquestions,strict=True)]
    return dict(schema_version=1, date_utc=datetime.now(timezone.utc).isoformat(),
        dataset=info, storage=stockage(), embedding=modele, parameters=PARAMETRES,
        unique_passages=len(textes), metrics=agreger(details), details=details,
        elapsed_seconds=time.monotonic()-debut,
        scope=f'Fixed annotated {split} pools; not retrieval over the full corpus.',
        test_set_read=split == 'test')


def ecrire_rapport(chemin, rapport):
    sortie = Path(chemin).resolve()
    racine = Path(__file__).resolve().parent
    if not sortie.is_relative_to((racine/'resultats').resolve()):
        raise ValueError('Les résultats détaillés restent locaux sous resultats/.')
    sortie.parent.mkdir(parents=True, exist_ok=True)
    temporaire = sortie.with_suffix(sortie.suffix+'.tmp')
    temporaire.write_text(json.dumps(rapport,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    temporaire.replace(sortie)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset', default=DATASET)
    p.add_argument('--output', default=SORTIE)
    p.add_argument('--split', choices=('validation', 'test'), default='validation')
    args = p.parse_args()
    if args.split == 'test' and args.dataset == DATASET:
        p.error('--split test exige un --dataset explicite.')
    rapport = evaluer(args.dataset, split=args.split)
    sortie = args.output if args.split != 'test' or args.output != SORTIE else 'resultats/evaluation-baseline-test.json'
    ecrire_rapport(sortie, rapport)
    print(json.dumps(rapport['metrics'],indent=2))
