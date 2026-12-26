"""Fine-tuning supervisé d'un cross-encoder, sans publication de modèle."""
import argparse
import json
import random
from pathlib import Path
import torch
from reranker import INITIAL, INITIAL_REVISION


def lire(chemin):
    donnees = [json.loads(l) for l in Path(chemin).read_text().splitlines() if l.strip()]
    if not donnees:
        raise ValueError('Dataset vide.')
    return donnees


def valider(train, evaluation, demo=False):
    if {x['query'].casefold().strip() for x in train} & {x['query'].casefold().strip() for x in evaluation}:
        raise ValueError('Une question apparaît dans train et évaluation.')
    for x in train+evaluation:
        if not x['candidates'] or not any(c['relevance'] > 0 for c in x['candidates']):
            raise ValueError('Chaque question doit avoir un candidat pertinent.')
        for c in x['candidates']:
            if not c['text'].strip() or not c['document'] or c['page'] < 1 or c['relevance'] not in (0, 1):
                raise ValueError('Candidat invalide.')
    if not demo and (len(train)+len(evaluation) < 800 or any(not x.get('verified') or not x.get('reviewer') for x in train+evaluation)):
        raise ValueError('Au moins 800 questions vérifiées avec reviewer sont requises. Utilise --demo pour un essai technique explicitement limité.')


def entrainer(args):
    from sentence_transformers import CrossEncoder
    train, evaluation = lire(args.train), lire(args.evaluation)
    valider(train, evaluation, args.demo)
    sortie = Path(args.output)
    if sortie.exists():
        raise ValueError('Le dossier de sortie existe déjà. Choisis une nouvelle version.')
    random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    modele = CrossEncoder(args.model, revision=INITIAL_REVISION if args.model == INITIAL else None,
                          max_length=512, device='cpu')
    paires = [(x['query'], c['text'], c['relevance']) for x in train for c in x['candidates']]
    optimiseur = torch.optim.AdamW(modele.model.parameters(), lr=2e-5)
    modele.model.train()
    pertes, etapes = [], 0
    for _ in range(args.epochs):
        random.shuffle(paires)
        for debut in range(0, len(paires), args.batch_size):
            lot = paires[debut:debut+args.batch_size]
            tokens = modele.tokenizer([x[0] for x in lot], [x[1] for x in lot],
                padding=True, truncation=True, max_length=512, return_tensors='pt')
            labels = torch.tensor([x[2] for x in lot], dtype=torch.float32)
            optimiseur.zero_grad()
            logits = modele.model(**tokens).logits.squeeze(-1)
            perte = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels)
            perte.backward()
            torch.nn.utils.clip_grad_norm_(modele.model.parameters(), 1.0)
            optimiseur.step()
            pertes.append(float(perte.detach()))
            etapes += 1
            if args.steps and etapes >= args.steps:
                break
        if args.steps and etapes >= args.steps:
            break
    modele.model.eval()
    modele.save_pretrained(str(sortie))
    manifeste = {'base_model': args.model, 'base_revision': INITIAL_REVISION if args.model == INITIAL else None,
                 'demo': args.demo, 'train_queries': len(train),
                 'evaluation_queries': len(evaluation), 'steps': etapes, 'seed': 42,
                 'mean_training_loss': sum(pertes)/len(pertes), 'loss': 'BCEWithLogitsLoss',
                 'note': 'Perte d’entraînement, pas mesure de généralisation.'}
    (sortie/'maintidoc-training.json').write_text(json.dumps(manifeste, ensure_ascii=False, indent=2))
    print(json.dumps(manifeste, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--train', default='datasets/demo/train.jsonl')
    p.add_argument('--evaluation', default='datasets/demo/evaluation.jsonl')
    p.add_argument('--model', default=INITIAL)
    p.add_argument('--output', default='models/reranker-maintidoc')
    p.add_argument('--epochs', type=int, default=1)
    p.add_argument('--batch-size', type=int, default=2)
    p.add_argument('--steps', type=int, default=0)
    p.add_argument('--demo', action='store_true')
    args = p.parse_args()
    if args.epochs < 1 or args.batch_size < 1 or args.steps < 0:
        p.error('epochs et batch-size doivent être positifs, steps doit être >= 0.')
    entrainer(args)
