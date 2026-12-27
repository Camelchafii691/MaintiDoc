"""Préparer un pilote de reranking vérifié, local et séparé par document.

Aucun extrait de PDF n'est embarqué dans ce script. Les sélecteurs et questions
ci-dessous sont des annotations ; les textes sont extraits des fichiers locaux.
Le registre local d'autorisations et de revue est obligatoire. --demo conserve
l'ancien corpus non vérifié, qui ne mesure pas la généralisation par document.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile

import pymupdf

RACINE = Path(__file__).resolve().parent
SORTIE = RACINE / 'resultats/datasets/reranker-v1'

DOCUMENTS = {'ehm': {'path': 'documents/manuel-maintenance-Goulds-e-HM.pdf',
         'split': 'train',
         'group': 'goulds-ehm-im254r01',
         'sha256': '518bcc3e0f1bff07e7c1132e8f7539c47a703a02e0086c9e73c4667a80a3a695'},
 'cat2010': {'path': 'documents/compresseurs/california-air-tools-2010a-2024-08.pdf',
             'split': 'validation',
             'group': 'california-air-tools-2010a',
             'sha256': '6685b09ac0d45a1b1e078132a0eec06e798d83c901bc5c21907e85122a4c4bd6'},
 'vic': {'path': 'documents/pompes/goulds-vic-iomgwvicr01.pdf',
         'split': 'test',
         'group': 'goulds-vic-iomgwvicr01',
         'sha256': '480ae6a59faff46c6ab53be92fc80ae900c834bcb160d0a9ab3de79f72fe2e77'}}

# Localisateurs sans texte des fabricants ; les figures utilisent leur légende
# textuelle associée, contrôlée visuellement, pas une description VLM générée.
def blocs(document, page, indices, type_contenu='texte', figure_bbox=None):
    s = dict(document=document, page=page, blocks=indices, type=type_contenu)
    if figure_bbox is not None:
        s['figure_bbox'] = figure_bbox
    return s


def ligne(document, page, table, row, headers=(0,), contexte=(), labels=None):
    s = dict(document=document, page=page, table=table, row=row,
             headers=list(headers), context_blocks=list(contexte), type='tableau')
    if labels:
        s['labels'] = labels
    return s


SOURCES = {
    'e-spares': blocs('ehm', 3, [32, 33, 34]),
    'e-sav': blocs('ehm', 7, [10, 11]),
    'e-storage': blocs('ehm', 4, [7, 8, 9, 10]),
    'e-location': blocs('ehm', 5, [5, 7, 8]),
    'e-pressure': dict(document='ehm', page=4, table=0, headers=[0, 1], context_blocks=[23, 24], type='tableau'),
    'e-bqe': ligne('ehm', 4, 0, 2, (0, 1), (23, 24)),
    'e-bve': ligne('ehm', 4, 0, 6, (0, 1), (23, 24)),
    'e-design': blocs('ehm', 4, [12, 13, 14, 15, 16]),
    'e-prime-procedure': blocs('ehm', 6, [20, 31, 32, 33, 34]),
    'e-plate': blocs('ehm', 4, [34, 35, 36], 'figure', [315, 410, 576, 610]),
    'e-prime-figure': blocs('ehm', 6, [20, 30], 'figure', [315, 355, 576, 506]),
    'e-foundation-figure': blocs('ehm', 6, [0, 1, 2], 'figure', [35, 71, 296, 391]),
    'e-single': ligne('ehm', 5, 0, 1, (), (18, 22), ['Type de pompe', 'Protection']),
    'e-three': ligne('ehm', 5, 0, 2, (), (18, 22), ['Type de pompe', 'Protection']),
    'e-service': blocs('ehm', 7, [8, 9]),
    'e-precautions': blocs('ehm', 7, [3, 4, 5, 6, 7]),
    'e-no-flow': ligne('ehm', 7, 0, 2, (0,), (12,)),
    'e-reduced': ligne('ehm', 7, 0, 3, (0,), (12,)),
    'e-trip': ligne('ehm', 7, 0, 1, (0,), (12,)),
    'e-no-start': ligne('ehm', 7, 1, 1, (0,), (12,)),
    'e-rotation': blocs('ehm', 6, [35, 36]),
    'e-wiring': blocs('ehm', 6, [4, 8, 9, 10, 11, 12]),
    'e-pn': blocs('ehm', 6, [15, 18, 19]),
    'c-drain': blocs('cat2010', 12, [2, 3, 4, 5, 6, 7, 8]),
    'c-filter': blocs('cat2010', 12, [10, 11, 12, 13, 14, 15]),
    'c-clean': blocs('cat2010', 12, [22, 23, 24]),
    'c-switch': blocs('cat2010', 12, [26, 27, 28]),
    'c-power': blocs('cat2010', 10, [2, 3, 6, 7, 8]),
    'c-extension': blocs('cat2010', 10, [9, 17, 18]),
    'c-drop': ligne('cat2010', 13, 0, 1),
    'c-unloader': ligne('cat2010', 13, 0, 2),
    'c-humming': ligne('cat2010', 13, 0, 5),
    'c-slow': ligne('cat2010', 13, 0, 6),
    'c-max-fault': ligne('cat2010', 13, 0, 11),
    'c-filter-figure': blocs('cat2010', 8, [3, 5, 19, 21, 23, 24, 25, 26], 'figure', [315, 95, 580, 680]),
    'c-hose': blocs('cat2010', 10, [26, 27, 28]),
    'v-x5wa': ligne('vic', 28, 0, 2, (0,), (1,)),
    'v-x5c': ligne('vic', 28, 0, 1, (0,), (1,)),
    'v-grease6600': ligne('vic', 22, 1, 4, (0, 1), (8, 9)),
    'v-grease2000': ligne('vic', 22, 1, 2, (0, 1), (8, 9)),
    'v-oil-level': blocs('vic', 22, [3, 4, 5, 6]),
    'v-oil-stop': blocs('vic', 22, [4, 7]),
    'v-warm': blocs('vic', 22, [8, 21, 22]),
    'v-lubes': blocs('vic', 13, [23, 24, 25]),
    'v-epdm': blocs('vic', 13, [26]),
    'v-order': blocs('vic', 29, [1, 2, 3]),
    'v-stock': blocs('vic', 29, [1, 4, 5]),
    'v-fig1': blocs('vic', 7, [7, 8, 1, 2], 'figure', [35, 20, 565, 775]),
    'v-fig2': blocs('vic', 8, [7, 8, 1, 2], 'figure', [35, 20, 565, 775]),
    'v-fig14': blocs('vic', 19, [3, 2], 'figure', [50, 20, 565, 770]),
    'v-fig13': blocs('vic', 18, [1, 29], 'figure', [35, 10, 300, 540]),
}

# Une question originale, un positif et au moins un négatif proche, toujours
# dans le même manuel. Aucune réponse des fabricants n'est recopiée ici.
EXEMPLES = [
    ('e01', 'Selon le manuel e-HM, quelles pièces faut-il utiliser pour remplacer des composants usés ou défectueux ?', 'e-spares', ['e-sav', 'e-pressure']),
    ('e02', 'Quelle plage de température ambiante est autorisée pour le stockage de la pompe e-HM ?', 'e-storage', ['e-location']),
    ('e03', 'Avec une garniture BQE sur une e-HM 1HM ou 3HM de sept étages ou plus, quelle limite de pression et de température donne le tableau ?', 'e-bqe', ['e-bve']),
    ('e04', 'La pompe e-HM est-elle auto-amorçante et quel type de construction décrit le manuel ?', 'e-design', ['e-prime-procedure']),
    ('e05', 'Sur le schéma de plaque signalétique e-HM, quel repère correspond à la pression maximale de fonctionnement ?', 'e-plate', ['e-foundation-figure']),
    ('e06', 'Sur le schéma d’amorçage e-HM de la section 5.1, que représente le repère 3 ?', 'e-prime-figure', ['e-foundation-figure']),
    ('e07', 'La protection thermique du moteur e-HM monophasé standard jusqu’à 3 HP est-elle intégrée et à réarmement automatique ?', 'e-single', ['e-three']),
    ('e08', 'Le manuel e-HM impose-t-il un entretien de routine à échéances fixes ?', 'e-service', ['e-precautions']),
    ('e09', 'Pour une e-HM qui démarre sans débiter de liquide, que vérifier sur l’aspiration et le clapet de pied ?', 'e-no-flow', ['e-reduced']),
    ('e10', 'Dans la ligne e-HM concernant le déclenchement de la protection après démarrage, que faire si des solides bloquent la roue ?', 'e-trip', ['e-no-start']),
    ('e11', 'Sur le moteur triphasé e-HM, quelle modification des conducteurs permet de corriger le sens de rotation ?', 'e-rotation', ['e-wiring']),
    ('e12', 'Quelle somme de pressions ne doit pas dépasser la pression nominale PN lors de la mise en service de la e-HM ?', 'e-pn', ['e-pressure']),
    ('c01', 'Quelle fréquence moyenne de purge du réservoir recommande le manuel du compresseur CAT 2010A ?', 'c-drain', ['c-filter']),
    ('c02', 'Que faut-il faire de l’élément du filtre à air du CAT 2010A s’il est colmaté ?', 'c-filter', ['c-clean']),
    ('c03', 'Quelles sont les plages préréglées de coupure et de redémarrage du pressostat du CAT 2010A en fonctionnement normal ?', 'c-switch', ['c-max-fault']),
    ('c04', 'Quelles limites de longueur et quel calibre de rallonge sont indiqués dans le manuel CAT 2010A ?', 'c-extension', ['c-power']),
    ('c05', 'Si la pression du réservoir CAT 2010A baisse à cause de fuites aux raccords, quel test et quelle correction sont indiqués ?', 'c-drop', ['c-unloader']),
    ('c06', 'Quelle cause et quelle action donne le tableau CAT 2010A pour un moteur qui ne démarre pas et bourdonne ?', 'c-humming', ['c-slow']),
    ('c07', 'Sur les photos et la consigne de montage du filtre CAT 2010A, où visser le filtre en regardant le compresseur de face ?', 'c-filter-figure', ['c-hose']),
    ('c08', 'Quels types de liquides de nettoyage sont explicitement interdits pour le CAT 2010A ?', 'c-clean', ['c-filter']),
    ('v01', 'Quelle cote X en pouces du collier de sable indique le tableau VIC pour le modèle 5WA ?', 'v-x5wa', ['v-x5c']),
    ('v02', 'Quel intervalle de graissage en heures indique le tableau VIC à 3500 tr/min et pour une charge de poussée de 6600 lb ?', 'v-grease6600', ['v-grease2000']),
    ('v03', 'Avec quelle huile faut-il rincer le réservoir du palier VIC lubrifié à l’huile lors des vidanges ?', 'v-oil-level', ['v-oil-stop']),
    ('v04', 'Après un regraissage du palier VIC, au bout de combien de temps sa température doit-elle normalement revenir à la normale ?', 'v-warm', ['v-grease6600']),
    ('v05', 'Quel type de lubrifiant est expressément signalé comme dommageable aux joints EPR ou EPDM de la pompe VIC ?', 'v-epdm', ['v-lubes']),
    ('v06', 'Quelles informations faut-il fournir pour commander des pièces de rechange de la pompe VIC ?', 'v-order', ['v-stock']),
    ('v07', 'Dans la configuration à garniture mécanique de la Figure 1 VIC, quel repère identifie la garniture mécanique ?', 'v-fig1', ['v-fig2']),
    ('v08', 'Dans la Figure 14 du palier VIC lubrifié à l’huile, quel repère identifie le bouchon de vidange ?', 'v-fig14', ['v-fig13']),
]


def empreinte(donnees):
    return hashlib.sha256(donnees).hexdigest()


def normaliser(texte):
    texte = re.sub(r'(?<=\w)-\s*\n\s*(?=\w)', '', texte)
    return ' '.join(texte.split())


def cle_texte(texte):
    return ' '.join(re.findall(r'\w+(?:\.\w+)*', normaliser(texte).casefold()))


def extraire_source(nom, documents):
    spec = SOURCES[nom]
    document = documents[spec['document']]
    if not 1 <= spec['page'] <= len(document):
        raise ValueError(f'{nom}: page PDF hors limites')
    page = document[spec['page'] - 1]
    blocs_page = page.get_text('blocks')
    morceaux, zones = [], []
    def ajouter_bloc(i):
        bloc = blocs_page[i]
        if bloc[6] != 0 or not bloc[4].strip():
            raise ValueError(f'{nom}: bloc textuel vide ou invalide')
        morceaux.append(bloc[4])
        zones.append(list(bloc[:4]))
    for i in spec.get('context_blocks', []) + spec.get('blocks', []):
        ajouter_bloc(i)
    if 'rect' in spec:
        rectangle = pymupdf.Rect(spec['rect'])
        if not page.rect.contains(rectangle):
            raise ValueError(f'{nom}: rectangle hors page')
        morceaux.append(page.get_text(clip=rectangle))
        zones.append(list(rectangle))
    if 'table' in spec:
        table = page.find_tables(strategy='lines_strict').tables[spec['table']]
        lignes = table.extract()
        indices = list(dict.fromkeys(spec.get('headers', []) + ([spec['row']] if 'row' in spec else list(range(len(lignes))))))
        for i in indices:
            cellules = [normaliser(c or '') for c in lignes[i]]
            if i == spec.get('row') and not cellules[0]:
                raise ValueError(f'{nom}: symptôme/étiquette manquant ; ligne fusionnée à revoir')
            if 'labels' in spec and i == spec.get('row'):
                if len(spec['labels']) != len(cellules):
                    raise ValueError(f'{nom}: colonnes incohérentes')
                morceaux.extend(f'{label} : {valeur}' for label, valeur in zip(spec['labels'], cellules, strict=True))
            else:
                morceaux.append(' | '.join(cellules))
            zones.extend([list(c) for c in table.rows[i].cells if c is not None])
    texte = '\n'.join(normaliser(m) for m in morceaux if m.strip())
    if len(cle_texte(texte).split()) < 5:
        raise ValueError(f'{nom}: extrait vide ou trop court')
    return texte, zones


def verifier_autorisations(revue):
    for ident, source in DOCUMENTS.items():
        droit = revue.get('documents', {}).get(ident, {})
        if (droit.get('sha256') != source['sha256'] or droit.get('local_use_authorized') is not True
                or not droit.get('authorization_reference') or droit.get('redistribution_authorized') is not False):
            raise ValueError(f'{ident}: autorisation locale explicite requise pour cette empreinte ; redistribution désactivée')
        fichier = RACINE / source['path']
        if empreinte(fichier.read_bytes()) != source['sha256']:
            raise ValueError(f'{ident}: le PDF a changé, nouvelle revue nécessaire')


def enregistrements(revue, verifies=True):
    verifier_autorisations(revue)
    if verifies:
        for doc, page in {(SOURCES[n]['document'], SOURCES[n]['page'])
                          for _, _, p, ns in EXEMPLES for n in [p] + ns}:
            rendu = revue.get('rendered_pages', {}).get(f'{doc}:{page}', {})
            chemin = (RACINE / rendu.get('path', '')).resolve()
            if (not chemin.is_relative_to((RACINE/'resultats').resolve())
                    or not chemin.is_file() or empreinte(chemin.read_bytes()) != rendu.get('sha256')):
                raise ValueError(f'{doc} page {page}: rendu PDF examiné manquant ou modifié')
    documents = {ident: pymupdf.open(RACINE / source['path']) for ident, source in DOCUMENTS.items()}
    try:
        candidats = {}
        for nom in sorted({s for _, _, p, ns in EXEMPLES for s in [p] + ns}):
            spec = SOURCES[nom]
            texte, zones = extraire_source(nom, documents)
            source = DOCUMENTS[spec['document']]
            candidats[nom] = dict(id=nom, document=Path(source['path']).name, page=spec['page'],
                text=texte, type=spec['type'], source_sha256=source['sha256'], document_group=source['group'],
                source_selector=spec, source_regions=zones, text_sha256=empreinte(texte.encode()))
        lignes = []
        for ident, question, positif, negatifs in EXEMPLES:
            doc = SOURCES[positif]['document']
            if any(SOURCES[n]['document'] != doc for n in negatifs):
                raise ValueError(f'{ident}: tous les candidats doivent appartenir au document de cet ensemble')
            controle = revue.get('examples', {}).get(ident, {})
            noms = [positif] + negatifs
            if verifies and (controle.get('approved') is not True or not controle.get('reviewer')
                    or controle.get('reviewer_type') != 'agent_source_review' or not controle.get('reviewed_at_utc')
                    or not controle.get('positive_rationale') or not controle.get('negative_rationale')
                    or controle.get('query_sha256') != empreinte(question.encode())
                    or controle.get('candidate_hashes') != {n: candidats[n]['text_sha256'] for n in noms}):
                raise ValueError(f'{ident}: revue des textes exacts et de leur pertinence requise')
            lignes.append(dict(id=ident, query=question, split=DOCUMENTS[doc]['split'], verified=verifies,
                reviewer=controle.get('reviewer') if verifies else None, human_reviewed=False,
                verification=controle if verifies else {'status':'pending_review'},
                candidates=[{**candidats[n], 'relevance':int(i == 0)} for i,n in enumerate(noms)]))
        return lignes
    finally:
        for document in documents.values(): document.close()


def controler(ensembles):
    if set(ensembles) != {'train', 'validation', 'test'} or any(not v for v in ensembles.values()):
        raise ValueError('Les trois ensembles non vides sont requis')
    ids, questions, groupes, documents, textes = set(), set(), {}, {}, {}
    candidats_total = 0
    for split, lignes in ensembles.items():
        for x in lignes:
            if not x.get('id') or not x.get('query', '').strip() or x.get('split') != split or x.get('verified') is not True or not x.get('reviewer'):
                raise ValueError('Champs requis manquants ou exemple non vérifié')
            q = cle_texte(x['query'])
            if x['id'] in ids or q in questions:
                raise ValueError('Doublon de question ou identifiant')
            ids.add(x['id']); questions.add(q)
            cs = x.get('candidates', [])
            if len(cs) < 2 or sum(c.get('relevance') == 1 for c in cs) != 1 or not any(c.get('relevance') == 0 for c in cs):
                raise ValueError('Un positif et au moins un négatif sont requis')
            vus, contenus_vus = set(), set()
            for c in cs:
                if (not c.get('id') or not c.get('document') or type(c.get('page')) is not int or c['page'] < 1
                        or not c.get('text', '').strip() or c.get('relevance') not in (0,1)
                        or not c.get('source_sha256') or not c.get('document_group')
                        or c.get('text_sha256') != empreinte(c['text'].encode())):
                    raise ValueError('Candidat incomplet ou empreinte de texte incorrecte')
                if c['id'] in vus:
                    raise ValueError('Candidat dupliqué dans une question')
                vus.add(c['id']); candidats_total += 1
                for registry, key in [(groupes, c['document_group']), (documents, c['source_sha256'])]:
                    if key in registry and registry[key] != split:
                        raise ValueError('Fuite de document, version ou groupe entre ensembles')
                    registry[key] = split
                t = cle_texte(c['text'])
                if t in contenus_vus:
                    raise ValueError('Même extrait positif et négatif dans une question')
                contenus_vus.add(t)
                if t in textes and textes[t][0] != split:
                    raise ValueError('Passage identique dans plusieurs ensembles')
                textes[t] = (split, c['id'])
    # Détecter les passages presque identiques sans laisser le nom du fichier
    # ou le numéro de page masquer une copie de contenu.
    shingle_sets = []
    for t, (split, ident) in textes.items():
        mots = t.split()
        shingle_sets.append((split, ident, {tuple(mots[i:i+5]) for i in range(len(mots)-4)}))
    for i,(split,ident,s) in enumerate(shingle_sets):
        for autre,ident2,s2 in shingle_sets[i+1:]:
            if split == autre or min(len(s),len(s2)) < 8:
                continue
            if len(s & s2) / min(len(s),len(s2)) >= .85:
                raise ValueError(f'Quasi-doublon inter-ensembles à revoir : {ident}, {ident2}')
    return dict(examples=sum(map(len,ensembles.values())), candidate_pairs=candidats_total,
                unique_passages=len(textes), reused_passage_occurrences=candidats_total-len(textes),
                documents=len(documents), document_leaks=0, duplicate_queries=0,
                missing_required_fields=0,
                exact_cross_split_duplicates=0, near_cross_split_duplicates=0)


def repertoire_sortie(chemin):
    sortie = Path(chemin).resolve()
    if not sortie.is_relative_to((RACINE/'resultats').resolve()):
        raise ValueError('Les données restent locales sous resultats/, ignoré par Git')
    return sortie


def ecrire_json(chemin, objet):
    chemin.write_text(json.dumps(objet,ensure_ascii=False,indent=2)+'\n')


def generer(sortie=SORTIE, mode='build'):
    sortie = repertoire_sortie(sortie)
    registre = sortie/'review.json'
    if mode == 'init':
        if registre.exists():
            raise ValueError('Le registre de revue existe déjà ; aucun écrasement')
        sortie.mkdir(parents=True,exist_ok=True)
        ecrire_json(registre, {'documents': {k:{'sha256':v['sha256'],'local_use_authorized':False,
            'redistribution_authorized':False,'authorization_reference':''} for k,v in DOCUMENTS.items()},
            'examples':{e[0]:{'approved':False} for e in EXEMPLES}})
        print(f'Registre à autoriser et à compléter : {registre}')
        return
    if not registre.is_file():
        raise ValueError('Registre local manquant : exécuter --init-review, puis autoriser les sources et examiner --preview')
    revue = json.loads(registre.read_text())
    lignes = enregistrements(revue, verifies=mode != 'preview')
    if mode == 'preview':
        (sortie/'preview.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in lignes))
        print(f'{len(lignes)} candidats de questions à relire ; aucune annotation déclarée vérifiée')
        return
    ensembles = {split:[x for x in lignes if x['split']==split] for split in ('train','validation','test')}
    controles = controler(ensembles)
    if mode == 'check':
        for split, attendus in ensembles.items():
            existants = [json.loads(l) for l in (sortie/f'{split}.jsonl').read_text().splitlines() if l.strip()]
            if existants != attendus:
                raise ValueError(f'{split}: fichier différent des sources et annotations vérifiées')
        manifeste = json.loads((sortie/'manifest.json').read_text())
        if manifeste.get('checks') != controles or manifeste.get('documents') != DOCUMENTS:
            raise ValueError('Manifeste incohérent avec les données et les documents')
        if manifeste['files'] != {f'{s}.jsonl':empreinte((sortie/f'{s}.jsonl').read_bytes()) for s in ensembles}:
            raise ValueError('Fichier modifié après génération')
        print('Contrôles PDF, revue, champs, doublons et séparation par document réussis.')
        return controles
    # Écrire une version complète après validation de tous les enregistrements.
    with tempfile.TemporaryDirectory(dir=sortie) as temporaire:
        temporaire = Path(temporaire)
        for split, donnees in ensembles.items():
            (temporaire/f'{split}.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in donnees))
        manifeste = dict(schema_version=1, generated_at_utc=datetime.now(timezone.utc).isoformat(),
            rights={'local_use_only':True,'redistribution_authorized':False}, expert_review=False,
            verification_kind='agent_source_review_with_text_and_rendered_pdf', documents=DOCUMENTS,
            checks=controles, splits={s:{'examples':len(v),'candidate_pairs':sum(len(x['candidates']) for x in v),
                'documents':sorted({c['document'] for x in v for c in x['candidates']}),
                'positive_types':dict(Counter(next(c['type'] for c in x['candidates'] if c['relevance']) for x in v))} for s,v in ensembles.items()},
            files={f'{s}.jsonl':empreinte((temporaire/f'{s}.jsonl').read_bytes()) for s in ensembles})
        ecrire_json(temporaire/'manifest.json',manifeste)
        for fichier in temporaire.iterdir(): fichier.replace(sortie/fichier.name)
    print(json.dumps({'splits':manifeste['splits'],'checks':controles},ensure_ascii=False,indent=2))
    return controles


# Compatibilité : corpus historique explicitement non vérifié.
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


def generer_demo():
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
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--demo', action='store_true', help='Ancien corpus non vérifié ; écrase uniquement datasets/demo')
    modes.add_argument('--init-review', action='store_true', help='Créer un registre local non autorisé et non vérifié')
    modes.add_argument('--preview', action='store_true', help='Extraire pour revue, sans marquer les exemples vérifiés')
    modes.add_argument('--check', action='store_true', help='Recontrôler les fichiers et leurs sources PDF')
    parser.add_argument('--output', default=str(SORTIE))
    args = parser.parse_args()
    if args.demo:
        generer_demo()
    else:
        mode = 'init' if args.init_review else 'preview' if args.preview else 'check' if args.check else 'build'
        generer(args.output, mode)
