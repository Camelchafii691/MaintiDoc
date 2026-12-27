from pathlib import Path

import pymupdf
import pytest

from depannage import categorie_symptome, lire_ligne
from lecture_document import extraire_lignes, formater_ligne, lire_document
from indexer_document import preparer_extraits


class Tableau:
    def extract(self):
        return [
            ['Problem', 'Cause and solution'],
            ['The pump starts but does not de-\nliver any liquid.', 'Air enters the suction pipes. • Check priming.'],
            ['The pump’s delivery is reduced.', 'Check restrictions. • Wrong rotation.'],
            ['The thermal protector is triggered.', 'Clean the clogged impeller.'],
        ]


def test_ligne_associe_uniquement_son_symptome_et_ses_solutions():
    passages = extraire_lignes(Tableau(), 'manuel.pdf', 7)
    assert len(passages) == 3
    p = passages[0]
    assert p['symptome'] == 'The pump starts but does not deliver any liquid.'
    assert p['solutions'] == 'Air enters the suction pipes. • Check priming.'
    assert lire_ligne(p['contenu']) == (p['symptome'], p['solutions'], 'manuel.pdf', 7)
    assert 'rotation' not in p['contenu'] and 'impeller' not in p['contenu']


def test_ligne_longue_reste_atomique_et_document_versionne():
    p = extraire_lignes(Tableau(), 'document.pdf', 7)[0]
    p['solutions'] = ' '.join(['vérification'] * 250)
    p['contenu'] = formater_ligne(p['symptome'], p['solutions'], 'document.pdf', 7)
    extraits = preparer_extraits([p], 'manuel-version.pdf')
    assert len(extraits) == 1
    ligne = lire_ligne(extraits[0][2])
    assert ligne == (p['symptome'], p['solutions'], 'manuel-version.pdf', 7)


def test_tableaux_retires_de_la_prose_sans_perdre_section_service(tmp_path):
    fichier = tmp_path / 'manuel.pdf'
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 40), 'Service: no scheduled routine maintenance.')
        for y in (100, 130, 180, 230):
            page.draw_line((40, y), (550, y))
        for x in (40, 240, 550):
            page.draw_line((x, 100), (x, 230))
        for x, y, texte in [
            (45, 120, 'Problem'), (245, 120, 'Cause and solution'),
            (45, 150, 'The pump delivers no liquid.'), (245, 150, 'Check suction and priming.'),
            (45, 200, 'Reduced delivery.'), (245, 200, 'Check rotation.'),
        ]:
            page.insert_text((x, y), texte, fontsize=10)
        pdf.save(fichier)
    _, passages, _ = lire_document(fichier)
    prose = ' '.join(p['contenu'] for p in passages if p['type'] == 'texte')
    assert 'scheduled routine maintenance' in prose
    assert 'rotation' not in prose and 'priming' not in prose
    lignes = [p for p in passages if p['type'] == 'tableau']
    assert len(lignes) == 2
    assert 'rotation' not in lignes[0]['contenu']
    assert 'priming' not in lignes[1]['contenu']


@pytest.mark.parametrize('question', [
    'Que vérifier si la pompe démarre sans débiter de liquide ?',
    'La pompe ne débite pas : que vérifier ?',
    'Absence de débit', 'The pump starts but does not deliver any liquid.',
])
def test_reponse_absence_debit_exclut_autres_lignes_et_modele(identites, monkeypatch, question):
    import agent_maintenance as a
    passages = [('manuel.pdf', 7, 'tableau', p['contenu'], .1) for p in extraire_lignes(Tableau(), 'manuel.pdf', 7)]
    # Même si la recherche renvoie d'autres lignes et de la prose contaminée,
    # elles ne doivent pas être utilisées pour construire la réponse.
    passages.insert(0, ('manuel.pdf', 7, 'texte', 'Check rotation. Clean the impeller.', .01))
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: passages)
    def interdit(*args, **kwargs):
        raise AssertionError('Le LLM ne doit pas pouvoir ajouter de causes.')
    monkeypatch.setattr(a, 'ChatOllama', interdit)
    r = a.repondre(question, 'manuel.pdf', 'test-alice')
    assert 'suction' in r.reponse and 'priming' in r.reponse
    assert 'rotation' not in r.reponse and 'impeller' not in r.reponse
    assert len(r.citations) == 1 and r.citations[0].type == 'tableau'
    assert lire_ligne(r.citations[0].extrait)[0] == 'The pump starts but does not deliver any liquid.'


def test_absence_de_ligne_ou_ancienne_indexation_demande_precision(identites, monkeypatch):
    import agent_maintenance as a
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: [('manuel.pdf', 7, 'texte', 'suction and rotation', .1)])
    r = a.repondre('Absence de débit', 'manuel.pdf', 'test-alice')
    assert r.clarification and not r.citations
    assert 'rotation' not in r.reponse


@pytest.mark.parametrize('question', [
    'Que signifie un voyant orange sur une machine dont je ne connais pas le modèle ?',
    'Voyant orange sur une machine inconnue',
    'Pourquoi cette LED est-elle orange ?',
    'Voyant rouge, modèle inconnu',
    'Que signifie le témoin orange ? Je ne connais pas le modèle.',
])
def test_voyant_inconnu_clarification_reelle_avant_recherche_et_llm(identites, monkeypatch, question):
    import agent_maintenance as a
    def interdit(*args, **kwargs):
        raise AssertionError('Pas de recherche ni de diagnostic pour une machine inconnue.')
    monkeypatch.setattr(a, 'rechercher', interdit)
    monkeypatch.setattr(a, 'ChatOllama', interdit)
    monkeypatch.setattr(a, 'analyser_photo', interdit)
    r = a.repondre(question, 'manuel.pdf', 'test-alice', photo=b'photo non interpretee')
    assert all(mot in r.clarification for mot in ('fabricant', 'modèle', 'contexte'))
    assert r.incertitudes and not r.citations and r.brouillon is None
    assert 'alerte' not in r.reponse and 'danger' not in r.reponse


def test_voyant_clarification_ne_contourne_pas_acl(identites):
    from agent_maintenance import repondre
    with pytest.raises(PermissionError):
        repondre('Voyant orange sur une machine inconnue', 'autre.pdf', 'test-alice')


def test_voyant_modele_identifie_sans_source_applicable(identites, monkeypatch):
    import agent_maintenance as a
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [('manuel.pdf', 3, 'texte', 'DANGER WARNING CAUTION', .1)])
    r = a.repondre('Modèle manuel : que signifie le voyant orange ?', 'manuel.pdf', 'test-alice')
    assert r.clarification and not r.citations


def test_recherche_depannage_filtre_avant_la_fusion(monkeypatch):
    import recherche_multimodale as r
    lignes = [('manuel.pdf', 7, 'tableau', p['contenu'], .1) for p in extraire_lignes(Tableau(), 'manuel.pdf', 7)]
    monkeypatch.setattr(r, 'chercher_passages', lambda *args, **kw: lignes)
    def interdit(*args, **kw):
        raise AssertionError('Les descriptions de figures ne sont pas des lignes de dépannage.')
    monkeypatch.setattr(r, 'chercher_images', interdit)
    resultat = r.rechercher('Absence de débit', 'manuel.pdf')
    assert len(resultat) == 1
    assert 'rotation' not in resultat[0][3]


@pytest.mark.parametrize('question, contenu, page, attendu', [
    ('Selon la section Spare parts, quelles pièces faut-il utiliser ?', 'Only use original spare parts.', 3, 'Utilise les pièces d’origine.'),
    ('Le manuel impose-t-il un entretien de routine à échéances fixes ?', 'The pump does not require any scheduled routine maintenance.', 7, 'Aucune échéance fixe n’est imposée.'),
])
def test_questions_deja_reussies_conservent_generation_et_citations(identites, monkeypatch, question, contenu, page, attendu):
    import agent_maintenance as a
    from schemas import GenerationDocumentaire
    class Agent:
        def invoke(self, contexte, **kwargs):
            assert contenu in str(contexte)
            return {'structured_response': GenerationDocumentaire(reponse=attendu, sources=[1])}
    monkeypatch.setattr(a, 'ChatOllama', lambda **kw: object())
    monkeypatch.setattr(a, 'create_agent', lambda **kw: Agent())
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [('manuel.pdf', page, 'texte', contenu, .1)])
    r = a.repondre(question, 'manuel.pdf', 'test-alice')
    assert r.reponse == attendu and r.citations[0].page == page


def test_colonne_entierement_vide_et_symptome_manquant_sans_inference():
    class Grille:
        def extract(self):
            return [['Problem', None, 'Cause and solution'],
                    ['No flow', None, 'Check priming'],
                    [None, None, 'Do not assign this to the preceding symptom']]
    lignes = extraire_lignes(Grille(), 'manuel.pdf', 7)
    assert len(lignes) == 1
    assert lire_ligne(lignes[0]['contenu']) == ('No flow', 'Check priming', 'manuel.pdf', 7)


def test_validation_rejette_melange_causes_et_clarification_absente():
    from scripts.valider_rag import verifier_depannage, verifier_clarification
    ligne = extraire_lignes(Tableau(), 'manuel.pdf', 7)[0]
    reponse = {'reponse': 'Check suction, priming and wrong rotation.',
               'citations': [{'document': 'manuel.pdf', 'page': 7, 'type': 'tableau', 'extrait': ligne['contenu']}],
               'clarification': None, 'incertitudes': []}
    assert not verifier_depannage(reponse, 'manuel.pdf')
    assert not verifier_clarification(reponse)


@pytest.mark.parametrize('symptome, attendu', [
    ('The pump’s delivery is reduced.', 'debit_reduit'),
    ('Le débit est insuffisant', 'debit_reduit'),
    ('La pompe ne démarre pas', 'demarrage'),
    ('The thermal protector is triggered', 'protection'),
    ('Absence de débit ou débit réduit ?', None),
])
def test_symptomes_voisins_ne_sont_pas_confondus(symptome, attendu):
    assert categorie_symptome(symptome) == attendu


def test_voyant_identifie_utilise_uniquement_source_explicitement_applicable(identites, monkeypatch):
    import agent_maintenance as a
    source = 'Le voyant orange du modèle manuel correspond au message indiqué dans cette section.'
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [('manuel.pdf', 4, 'texte', source, .1)])
    def interdit(*args, **kw):
        raise AssertionError('Ne pas inventer une interprétation supplémentaire.')
    monkeypatch.setattr(a, 'ChatOllama', interdit)
    r = a.repondre('Modèle manuel : que signifie le voyant orange ?', 'manuel.pdf', 'test-alice')
    assert r.reponse.endswith(source) and r.citations[0].page == 4
    assert r.clarification is None


def test_plusieurs_lignes_distinctes_demandent_une_precision(identites, monkeypatch):
    import agent_maintenance as a
    p = extraire_lignes(Tableau(), 'manuel.pdf', 7)[0]
    autre = formater_ligne(p['symptome'], 'Different operating conditions require another check.', 'manuel.pdf', 8)
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [
        ('manuel.pdf', 7, 'tableau', p['contenu'], .1), ('manuel.pdf', 8, 'tableau', autre, .2)])
    r = a.repondre('Absence de débit', 'manuel.pdf', 'test-alice')
    assert r.clarification and not r.citations


def test_ligne_document_incorrect_ne_devient_pas_une_source(identites, monkeypatch):
    import agent_maintenance as a
    contenu = formater_ligne('No flow', 'Private recommendation', 'autre.pdf', 7)
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kw: [('autre.pdf', 7, 'tableau', contenu, .1)])
    r = a.repondre('Absence de débit', 'manuel.pdf', 'test-alice')
    assert r.clarification and not r.citations
    assert 'Private' not in r.reponse


@pytest.mark.parametrize('question', ['Absence de débit ou débit réduit ?', 'La pompe vibre, quel dépannage effectuer ?'])
def test_symptome_ambigu_ou_non_pris_en_charge_ne_declenche_pas_generation(identites, monkeypatch, question):
    import agent_maintenance as a
    def interdit(*args, **kw):
        raise AssertionError('Aucune génération libre sans ligne de dépannage isolée.')
    monkeypatch.setattr(a, 'ChatOllama', interdit)
    monkeypatch.setattr('recherche_multimodale.chercher_passages', interdit)
    monkeypatch.setattr('recherche_multimodale.chercher_images', interdit)
    r = a.repondre(question, 'manuel.pdf', 'test-alice')
    assert r.clarification and not r.citations


def test_analyse_pdf_compte_tableaux_et_non_lignes(client, monkeypatch):
    from io import BytesIO
    import lecture_document
    with pymupdf.open() as pdf:
        pdf.new_page()
        donnees = pdf.tobytes()
    passages = [
        {'page': 1, 'type': 'tableau', 'tableau': 1, 'contenu': 'ligne A'},
        {'page': 1, 'type': 'tableau', 'tableau': 1, 'contenu': 'ligne B'},
        {'page': 1, 'type': 'tableau', 'tableau': 2, 'contenu': 'ligne C'},
    ]
    monkeypatch.setattr(lecture_document, 'lire_document', lambda p: (1, passages, []))
    r = client.post('/documents/analyze', headers={'Authorization': 'Bearer test-alice'},
                    files={'pdf': ('manuel.pdf', donnees, 'application/pdf')})
    assert r.status_code == 200
    assert r.json()['tableaux'] == 2
