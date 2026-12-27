"""Tests synthétiques : aucun extrait de manuel ni téléchargement de modèle."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import torch

import entrainer_reranker as t
import evaluer_baseline as b
import evaluer_reranker as r


def exemple(split):
    candidats = [dict(id='positif', text=f'Instruction applicable {split}.', relevance=1),
                 dict(id='negatif', text=f'Autre instruction {split}.', relevance=0)]
    for c in candidats:
        c.update(document=f'{split}.pdf', page=3, type='texte',
                 source_sha256=b.sha256(split.encode()), document_group=split,
                 text_sha256=b.sha256(c['text'].encode()))
    return dict(id=split+'-q', query=f'Question pour {split} ?', split=split,
                verified=True, reviewer='test synthétique', candidates=candidats)


@pytest.fixture
def corpus(tmp_path):
    fichiers = {}
    for split in ('train','validation','test'):
        p = tmp_path/(split+'.jsonl')
        p.write_text(json.dumps(exemple(split))+'\n')
        fichiers[split] = p
    manifeste = dict(files={p.name:b.sha256(p.read_bytes()) for p in fichiers.values()},
        documents={s:dict(sha256=b.sha256(s.encode()),split=s,group=s) for s in fichiers})
    (tmp_path/'manifest.json').write_text(json.dumps(manifeste))
    return fichiers


@pytest.mark.parametrize('split',['train','validation','test'])
def test_lecture_split_explicite(corpus,split):
    lignes, info = b.lire_dataset(corpus[split],split)
    assert info['split'] == split and lignes[0]['split'] == split


def test_test_reste_refuse_par_defaut(corpus):
    with pytest.raises(ValueError,match='réservé'):
        b.lire_validation(corpus['test'])


@pytest.mark.parametrize('champ',['document','source_sha256','document_group','text_sha256'])
def test_fuites_document_et_passage_refusees(champ):
    train, val = [exemple('train')], [exemple('validation')]
    val[0]['candidates'][0][champ] = train[0]['candidates'][0][champ]
    with pytest.raises(ValueError,match='Fuite'):
        t.valider(train,val,demo=True)


def test_question_commune_normalisee_refusee():
    train, val = [exemple('train')], [exemple('validation')]
    val[0]['query'] = '  QUESTION   POUR train ? '
    with pytest.raises(ValueError,match='question'):
        t.valider(train,val,demo=True)


def test_seuil_final_800_inchange():
    train, val = [exemple('train')], [exemple('validation')]
    t.valider(train,val,demo=True)
    with pytest.raises(ValueError,match='800'):
        t.valider(train,val,demo=False)
    grand_train=[dict(exemple('train'),id=f'q-{i}',query=f'Question train {i} ?') for i in range(799)]
    t.valider(grand_train,val,demo=False)


@pytest.mark.parametrize('champ,valeur',[('verified',False),('reviewer',None),('split','test')])
def test_demo_ne_contourne_pas_les_controles(champ,valeur):
    train, val = [exemple('train')], [exemple('validation')]
    train[0][champ] = valeur
    with pytest.raises(ValueError):
        t.valider(train,val,demo=True)


@pytest.fixture
def modele_minuscule(monkeypatch):
    appels = []
    class Reseau(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.poids = torch.nn.Parameter(torch.tensor(0.2))
        @property
        def dtype(self):
            return self.poids.dtype
        def forward(self,input_ids):
            appels.append(('gradient',input_ids.tolist()))
            return SimpleNamespace(logits=input_ids.float()*self.poids)
    class Encodeur:
        def __init__(self,nom,**kwargs):
            appels.append(('chargement',nom,kwargs))
            self.model = Reseau()
            self.adapte = Path(nom).is_dir()
        def tokenizer(self,questions,textes,**kwargs):
            if kwargs.get('return_tensors') == 'pt':
                assert all('train' in x for x in questions)
                return {'input_ids':torch.tensor([[1] for _ in questions])}
            return {'input_ids':[[1,2] for _ in questions]}
        def predict(self,paires,**kwargs):
            assert not self.model.training
            appels.append(('validation',paires))
            return [float(('applicable' in texte) != self.adapte) for _,texte in paires]
        def save_pretrained(self,dossier):
            p=Path(dossier);p.mkdir(parents=True)
            (p/'config.json').write_text('{}')
            (p/'model.safetensors').write_text(str(float(self.model.poids.detach())))
    monkeypatch.setitem(sys.modules,'sentence_transformers',SimpleNamespace(CrossEncoder=Encodeur))
    return appels


@pytest.fixture
def modele_entraine(corpus,monkeypatch,modele_minuscule):
    monkeypatch.setattr(t,'__file__',str(corpus['train'].parent/'entrainer_reranker.py'))
    args=SimpleNamespace(train=corpus['train'],evaluation=corpus['validation'],model=t.INITIAL,
        output=corpus['train'].parent/'models'/'demo',epochs=1,batch_size=2,steps=0,demo=True)
    original=Path.read_bytes
    def lecture(p):
        assert p.name != 'test.jsonl', 'Le test doit rester fermé pendant l’entraînement.'
        return original(p)
    with monkeypatch.context() as m:
        m.setattr(Path,'read_bytes',lecture)
        manifeste=t.entrainer(args)
    return args,manifeste,modele_minuscule


def test_entrainement_suit_validation_sauvegarde_empreintes_sans_test(modele_entraine):
    args,m,appels=modele_entraine
    assert m['steps']==1 and m['demo'] is True and m['test_set_read'] is False
    assert m['base_model']==t.INITIAL and m['base_revision']==t.INITIAL_REVISION
    assert m['parameters']['learning_rate']==2e-5
    assert m['parameters']['optimizer']=='AdamW'
    assert m['datasets']['train']['sha256']==b.sha256(args.train.read_bytes())
    assert m['datasets']['validation']['sha256']==b.sha256(args.evaluation.read_bytes())
    assert [x['epoch'] for x in m['validation_history']]==[0,1]
    assert all(x['validation']['metrics']['mrr@10']==1 for x in m['validation_history'])
    assert len([x for x in appels if x[0]=='validation'])==2
    assert t.verifier_modele(args.output)==m
    with pytest.raises(ValueError,match='existe déjà'):
        t.entrainer(args)


def test_modele_modifie_detecte(modele_entraine):
    args,_,_=modele_entraine
    (args.output/'model.safetensors').write_text('modifié')
    with pytest.raises(ValueError,match='changé'):
        t.verifier_modele(args.output)


def test_autre_checkpoint_refuse(modele_entraine):
    args,_,_=modele_entraine
    args.model='autre-modele'
    with pytest.raises(ValueError,match='même modèle'):
        t.entrainer(args)


def test_test_sans_gel_refuse_avant_lecture(tmp_path):
    with pytest.raises(ValueError,match='protocole figé'):
        r.evaluer(tmp_path/'test.jsonl',split='test',adapted='absent')


@pytest.fixture
def protocole(corpus,modele_entraine,monkeypatch):
    args,m,_=modele_entraine
    monkeypatch.setattr(r,'__file__',str(corpus['train'].parent/'evaluer_reranker.py'))
    monkeypatch.setattr(b,'__file__',str(corpus['train'].parent/'evaluer_baseline.py'))
    monkeypatch.setenv('MAINTIDOC_STORAGE','qdrant')
    _,info=b.lire_validation(corpus['validation'])
    rapport=dict(dataset=info,metrics={m:{'mrr@10':1} for m in ('embeddings','pretrained','adapted')},storage='qdrant',
        embedding={'name':'bge-m3','digest':'digest'},adapted=dict(model_files=m['model_files'],
            training_manifest_sha256=b.sha256((args.output/t.MANIFESTE).read_bytes())))
    p=corpus['train'].parent/'resultats'/'validation.json'
    b.ecrire_rapport(p,rapport)
    gel=p.with_name('protocole.json')
    original=Path.read_bytes
    def lecture(p):
        assert p.name != 'test.jsonl', 'Le gel ne doit pas lire le test.'
        return original(p)
    with monkeypatch.context() as patch:
        patch.setattr(Path,'read_bytes',lecture)
        frozen=r.figer_protocole(gel,p,args.output,corpus['validation'])
    return gel,frozen,args,p


def test_gel_sans_lecture_test_avec_empreintes_et_sans_ecrasement(corpus,protocole):
    gel,frozen,args,p=protocole
    assert frozen['dataset_files']['test.jsonl']==b.sha256(corpus['test'].read_bytes())
    assert r.verifier_protocole(gel,corpus['test'],args.output)==frozen
    with pytest.raises(ValueError,match='déjà figé'):
        r.figer_protocole(gel,p,args.output,corpus['validation'])


def test_gel_exige_la_comparaison_des_trois_methodes(corpus,protocole):
    gel,_,args,p=protocole
    rapport=json.loads(p.read_text())
    del rapport['metrics']['pretrained']
    p.write_text(json.dumps(rapport))
    with pytest.raises(ValueError,match='trois méthodes'):
        r.figer_protocole(gel.with_name('incomplet.json'),p,args.output,corpus['validation'])


@pytest.mark.parametrize('changement',['modele','parametres','manifeste','test','stockage'])
def test_modifications_apres_gel_refusees(corpus,protocole,monkeypatch,changement):
    gel,_,args,_=protocole
    if changement=='modele':
        (args.output/'model.safetensors').write_text('autre')
    elif changement=='parametres':
        monkeypatch.setattr(r,'INFERENCE',dict(r.INFERENCE,max_length=256))
    elif changement=='manifeste':
        (corpus['train'].parent/'manifest.json').write_text('{}')
    elif changement=='test':
        corpus['test'].write_text('autre')
    else:
        monkeypatch.setenv('MAINTIDOC_STORAGE','pgvector')
    with pytest.raises(ValueError):
        r.verifier_protocole(gel,corpus['test'],args.output)


def test_trois_classements_meme_pool(corpus,modele_entraine,monkeypatch):
    args,m,_=modele_entraine
    x=exemple('validation'); _,info=b.lire_validation(corpus['validation'])
    base=dict(dataset=info,storage='qdrant',embedding={'name':'bge-m3'},
        parameters=b.PARAMETRES,details=[b.noter_classement(x,[1.,0.])],
        elapsed_seconds=0.1,date_utc='date')
    base['metrics']=b.agreger(base['details'])
    p=corpus['train'].parent/'baseline.json';p.write_text(json.dumps(base))
    monkeypatch.setenv('MAINTIDOC_STORAGE','qdrant')
    monkeypatch.setattr(r,'modele_ollama',lambda:{'name':'bge-m3'})
    rapport=r.evaluer(corpus['validation'],p,adapted=args.output)
    assert set(rapport['metrics'])=={'embeddings','pretrained','adapted'}
    d=rapport['details'][0]
    for methode in ('pretrained','adapted'):
        assert d[methode]['candidate_input_hashes']==d['baseline']['candidate_input_hashes']
        assert set(d[methode]['ranking'])==set(d['baseline']['ranking'])
    assert rapport['adapted']['training_steps']==1
    assert rapport['test_set_read'] is False
    assert rapport['metrics']['pretrained']['mrr@10']==1
    assert rapport['metrics']['adapted']['mrr@10']==0.5
    assert rapport['metrics']['adapted']['ndcg@10']==pytest.approx(1/1.584962500721156)


def test_evaluation_finale_utilise_le_gel_et_les_trois_methodes(corpus,protocole,monkeypatch):
    gel,frozen,args,_=protocole
    x=exemple('test'); _,info=b.lire_dataset(corpus['test'],'test')
    base=dict(dataset=info,storage='qdrant',embedding=frozen['embedding'],
        parameters=b.PARAMETRES,details=[b.noter_classement(x,[1.,0.])],
        elapsed_seconds=0.1,date_utc='date')
    base['metrics']=b.agreger(base['details'])
    p=corpus['test'].parent/'baseline-test.json';p.write_text(json.dumps(base))
    monkeypatch.setattr(r,'modele_ollama',lambda:frozen['embedding'])
    rapport=r.evaluer(corpus['test'],p,split='test',adapted=args.output,protocol=gel)
    assert rapport['test_set_read'] is True
    assert rapport['frozen_protocol_sha256']==b.sha256(gel.read_bytes())
    assert rapport['post_test_policy']==frozen['policy']
    assert set(rapport['metrics'])=={'embeddings','pretrained','adapted'}
    assert rapport['metrics']['adapted']['mrr@10']==0.5
