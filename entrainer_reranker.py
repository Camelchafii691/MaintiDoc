"""Fine-tuning local de démonstration ; validation séparée par document."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
import math
import os
import random
from pathlib import Path

import torch

from evaluer_baseline import agreger, lire_dataset, noter_classement, sha256
from reranker import INITIAL, INITIAL_REVISION

TRAIN = 'resultats/datasets/reranker-v1/train.jsonl'
VALIDATION = 'resultats/datasets/reranker-v1/validation.jsonl'
SORTIE = 'models/reranker-maintidoc-v1-demo'
MANIFESTE = 'maintidoc-training.json'


def lire(chemin, split='train'):
    return lire_dataset(chemin, split)[0]


def valider(train, evaluation, demo=False):
    questions = lambda lignes: {' '.join(x['query'].casefold().split()) for x in lignes}
    if questions(train) & questions(evaluation):
        raise ValueError('Une question apparaît dans train et validation.')
    if any(x.get('split') != split for split, lignes in [('train', train), ('validation', evaluation)] for x in lignes):
        raise ValueError('Split incorrect pour l’entraînement ou la validation.')
    if any(not x.get('verified') or not x.get('reviewer') for x in train+evaluation):
        raise ValueError('Chaque exemple doit être vérifié avec reviewer, même en démonstration.')
    for champ in ('document', 'source_sha256', 'document_group', 'text_sha256'):
        def valeurs(lignes):
            return {c[champ] for x in lignes for c in x['candidates'] if c.get(champ)}
        if valeurs(train) & valeurs(evaluation):
            raise ValueError(f'Fuite entre train et validation : {champ}.')
    if not demo and len(train)+len(evaluation) < 800:
        raise ValueError('Au moins 800 questions vérifiées avec reviewer sont requises. Utilise --demo pour un essai technique explicitement limité.')


def empreintes_modele(dossier):
    racine = Path(dossier)
    fichiers = sorted(p for p in racine.rglob('*') if p.is_file() and p.name != MANIFESTE)
    if not fichiers:
        raise ValueError('Modèle sauvegardé vide.')
    return {str(p.relative_to(racine)): sha256(p.read_bytes()) for p in fichiers}


def verifier_modele(dossier):
    racine = Path(dossier)
    manifeste = json.loads((racine/MANIFESTE).read_text())
    if manifeste.get('base_model') != INITIAL or manifeste.get('base_revision') != INITIAL_REVISION:
        raise ValueError('Le modèle adapté ne provient pas du checkpoint préentraîné attendu.')
    if manifeste.get('model_files') != empreintes_modele(racine):
        raise ValueError('Les fichiers du modèle adapté ont changé.')
    return manifeste


def mesurer_validation(modele, lignes):
    modele.model.eval()
    details = []
    for x in lignes:
        scores = modele.predict([(x['query'], c['text']) for c in x['candidates']],
                                batch_size=4, show_progress_bar=False)
        details.append(noter_classement(x, scores))
    return dict(metrics=agreger(details), details=details)


def entrainer(args):
    from sentence_transformers import CrossEncoder
    if args.epochs < 1 or args.batch_size < 1 or args.steps < 0:
        raise ValueError('epochs et batch-size doivent être positifs, steps doit être >= 0.')
    if args.model != INITIAL:
        raise ValueError('Cet essai doit partir du même modèle préentraîné que la baseline.')
    train, info_train = lire_dataset(args.train, 'train')
    evaluation, info_validation = lire_dataset(args.evaluation, 'validation')
    valider(train, evaluation, args.demo)
    sortie = Path(args.output).resolve()
    if not sortie.is_relative_to((Path(__file__).resolve().parent/'models').resolve()):
        raise ValueError('Les modèles restent locaux sous models/.')
    if sortie.exists():
        raise ValueError('Le dossier de sortie existe déjà. Choisis une nouvelle version.')
    parametres = dict(epochs=args.epochs, batch_size=args.batch_size, max_steps=args.steps,
        learning_rate=2e-5, weight_decay=0.01, optimizer='AdamW', loss='BCEWithLogitsLoss',
        max_grad_norm=1.0, max_length=512, seed=42, torch_threads=4, device='cpu',
        checkpoint_selection='fixed_final_epoch; no validation-based checkpoint selection',
        validation_batch_size=4, scheduler=None)
    random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    modele = CrossEncoder(INITIAL, revision=INITIAL_REVISION, max_length=512, device='cpu',
                          local_files_only=os.getenv('HF_HUB_OFFLINE') == '1')
    parametres['dtype'] = str(modele.model.dtype)
    paires = [(x['query'], c['text'], c['relevance']) for x in train for c in x['candidates']]
    tokenisation = modele.tokenizer([x[0] for x in paires], [x[1] for x in paires],
                                   padding=False, truncation=False)
    tailles = [len(x) for x in tokenisation['input_ids']]
    historique = [dict(epoch=0, steps=0, validation=mesurer_validation(modele, evaluation))]
    optimiseur = torch.optim.AdamW(modele.model.parameters(), lr=2e-5, weight_decay=0.01)
    pertes, etapes = [], 0
    for epoque in range(args.epochs):
        random.shuffle(paires)
        modele.model.train()
        pertes_epoque = []
        for debut in range(0, len(paires), args.batch_size):
            lot = paires[debut:debut+args.batch_size]
            tokens = modele.tokenizer([x[0] for x in lot], [x[1] for x in lot],
                padding=True, truncation=True, max_length=512, return_tensors='pt')
            labels = torch.tensor([x[2] for x in lot], dtype=torch.float32)
            optimiseur.zero_grad()
            logits = modele.model(**tokens).logits.squeeze(-1)
            perte = torch.nn.functional.binary_cross_entropy_with_logits(logits, labels)
            if not math.isfinite(float(perte.detach())):
                raise ValueError('Perte non finie : entraînement interrompu.')
            perte.backward()
            torch.nn.utils.clip_grad_norm_(modele.model.parameters(), 1.0)
            optimiseur.step()
            pertes.append(float(perte.detach()))
            pertes_epoque.append(float(perte.detach()))
            etapes += 1
            if args.steps and etapes >= args.steps:
                break
        suivi = dict(epoch=epoque+1, steps=etapes, mean_batch_loss=sum(pertes_epoque)/len(pertes_epoque),
                     validation=mesurer_validation(modele, evaluation))
        historique.append(suivi)
        print(json.dumps({k:v for k,v in suivi.items() if k != 'validation'} |
                         {'validation_metrics':suivi['validation']['metrics']}, ensure_ascii=False), flush=True)
        if args.steps and etapes >= args.steps:
            break
    for chemin, info in [(args.train, info_train), (args.evaluation, info_validation)]:
        if sha256(Path(chemin).read_bytes()) != info['sha256']:
            raise ValueError('Les données ont changé pendant l’entraînement.')
    modele.model.eval()
    modele.save_pretrained(str(sortie))
    manifeste = dict(schema_version=2, date_utc=datetime.now(timezone.utc).isoformat(),
        base_model=INITIAL, base_revision=INITIAL_REVISION, demo=args.demo,
        datasets={'train':info_train, 'validation':info_validation}, parameters=parametres,
        train_queries=len(train), evaluation_queries=len(evaluation), train_pairs=len(paires),
        steps=etapes, mean_training_loss=sum(pertes)/len(pertes), validation_history=historique,
        tokenization={'max_train_pair_tokens':max(tailles), 'truncated_train_pairs':sum(t>512 for t in tailles)},
        packages={p:version(p) for p in ('sentence-transformers','transformers','torch')},
        model_files=empreintes_modele(sortie), test_set_read=False,
        note='Démonstration technique ; aucune sélection sur le test, aucune validation experte revendiquée.')
    (sortie/MANIFESTE).write_text(json.dumps(manifeste, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    print(f'Modèle et manifeste sauvegardés : {sortie}', flush=True)
    return manifeste


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--train', default=TRAIN)
    p.add_argument('--evaluation', default=VALIDATION)
    p.add_argument('--model', default=INITIAL, choices=[INITIAL])
    p.add_argument('--output', default=SORTIE)
    p.add_argument('--epochs', type=int, default=1)
    p.add_argument('--batch-size', type=int, default=2)
    p.add_argument('--steps', type=int, default=0)
    p.add_argument('--demo', action='store_true')
    return p.parse_args()


if __name__ == '__main__':
    entrainer(arguments())
