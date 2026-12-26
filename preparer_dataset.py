"""Petit corpus de démonstration traçable ; ne remplace pas une annotation experte."""
import json
from pathlib import Path
import pymupdf

TRAIN = [
    ('Quel est le but du manuel ?', 3),
    ('Quelles pièces de rechange faut-il utiliser ?', 3),
    ('Quelles précautions prendre pendant le transport de la pompe ?', 4),
    ('Comment stocker la pompe ?', 4),
    ('À quoi sert la plaque signalétique ?', 4),
    ('Quel type de pompe est le modèle e-HM ?', 4),
    ('Quelles protections électriques sont prévues pour le moteur monophasé ?', 5),
    ('Comment choisir l’emplacement de la pompe ?', 5),
    ('Comment installer la pompe sur une fondation en béton ?', 6),
    ('Comment amorcer la pompe ?', 6),
    ('Que faire si la pompe ne démarre pas ?', 7),
    ('Que vérifier si le débit est réduit ?', 7),
]
EVAL = [
    ('Quelles précautions électriques prendre avant la maintenance ?', 7),
    ('La pompe exige-t-elle un entretien de routine planifié ?', 7),
    ('Quels liquides sont adaptés à la pompe e-HM ?', 4),
    ('Comment raccorder la tuyauterie à la pompe ?', 6),
]


def generer():
    source = Path('documents/manuel-maintenance-Goulds-e-HM.pdf')
    with pymupdf.open(source) as pdf:
        candidats = [{'id': f'ehm-p{i+1}', 'document': source.name, 'page': i+1,
                     'text': p.get_text()} for i, p in enumerate(pdf) if 2 <= i <= 6]
    dossier = Path('datasets/demo')
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, questions in [('train', TRAIN), ('evaluation', EVAL)]:
        with (dossier/f'{nom}.jsonl').open('w') as f:
            for i, (question, page) in enumerate(questions):
                record = {'id': f'{nom}-{i+1}', 'query': question, 'verified': False,
                          'reviewer': None, 'candidates': [{**c, 'relevance': int(c['page'] == page)} for c in candidats]}
                f.write(json.dumps(record, ensure_ascii=False)+'\n')
    print('12 questions train, 4 évaluation ; annotations de démonstration à vérifier.')


if __name__ == '__main__':
    generer()
