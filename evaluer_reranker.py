"""nDCG@5 et MRR@10 sur un pool fixé de candidats annotés."""
import argparse
import json
import math
import time
from pathlib import Path

import ollama

from reranker import INITIAL, INITIAL_REVISION


def ndcg(relevances, k=5):
    def dcg(valeurs):
        return sum((2**r-1)/math.log2(i+2) for i, r in enumerate(valeurs[:k]))
    ideal = dcg(sorted(relevances, reverse=True))
    return dcg(relevances)/ideal if ideal else 0.0


def mrr(relevances, k=10):
    return next((1/(i+1) for i, r in enumerate(relevances[:k]) if r > 0), 0.0)


def cosinus(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))/(math.sqrt(sum(x*x for x in a))*math.sqrt(sum(x*x for x in b)))


def evaluer(dataset, adapted):
    from sentence_transformers import CrossEncoder
    lignes = [json.loads(l) for l in Path(dataset).read_text().splitlines() if l.strip()]
    if not lignes:
        raise ValueError('Évaluation vide.')
    modeles = {'initial': CrossEncoder(INITIAL, revision=INITIAL_REVISION, max_length=512, device='cpu'),
               'adapted': CrossEncoder(adapted, max_length=512, device='cpu')}
    details = []
    for x in lignes:
        candidats = x['candidates']
        vq = ollama.embed(model='nomic-embed-text', input='search_query: '+x['query']).embeddings[0]
        # Même pool et même troncature pour le calcul de la baseline.
        vecteurs = ollama.embed(model='nomic-embed-text', input=['search_document: '+c['text'] for c in candidats]).embeddings
        configurations = {'none': [cosinus(vq, v) for v in vecteurs]}
        for nom, modele in modeles.items():
            configurations[nom] = modele.predict([(x['query'], c['text']) for c in candidats],
                batch_size=2, show_progress_bar=False).tolist()
        for nom, scores in configurations.items():
            ordre = sorted(range(len(candidats)), key=lambda i: scores[i], reverse=True)
            pertinence = [candidats[i]['relevance'] for i in ordre]
            details.append({'query_id': x['id'], 'mode': nom, 'ndcg@5': ndcg(pertinence),
                            'mrr@10': mrr(pertinence), 'ranking': [candidats[i]['id'] for i in ordre]})
    return {'queries': len(lignes), 'verified': all(x.get('verified') for x in lignes),
            'scope': 'pool de candidats fixe, mêmes documents dans train et évaluation : pas une mesure de généralisation inter-documents',
            'models': {'none': 'nomic-embed-text', 'initial': INITIAL, 'adapted': adapted},
            'metrics': {nom: {m: sum(x[m] for x in details if x['mode'] == nom)/len(lignes)
                             for m in ('ndcg@5', 'mrr@10')} for nom in ('none', 'initial', 'adapted')},
            'details': details}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--dataset', default='datasets/demo/evaluation.jsonl')
    p.add_argument('--adapted', default='models/reranker-maintidoc-demo')
    p.add_argument('--output', default='resultats/evaluation-reranker.json')
    args = p.parse_args()
    debut = time.monotonic()
    rapport = evaluer(args.dataset, args.adapted)
    rapport['latency_seconds'] = time.monotonic()-debut
    sortie = Path(args.output)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2))
    print(json.dumps(rapport['metrics'], indent=2))
