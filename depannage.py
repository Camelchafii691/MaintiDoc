"""Règles de sélection des lignes de dépannage, sans génération de causes."""
import re
import unicodedata


def normaliser(texte):
    texte = unicodedata.normalize('NFKD', texte.lower())
    texte = ''.join(c for c in texte if not unicodedata.combining(c))
    return ' '.join(texte.split())


REGLES_SYMPTOMES = {
        'absence_debit': r'sans debit|sans debiter|ne debite (?:\w+ )?(?:pas|plus)|(?:pas|absence|aucun) de debit|aucun debit|debit (?:nul|inexistant)|does not deliver|delivers no liquid|no flow|not delivering',
        'debit_reduit': r'debit (?:est )?(?:reduit|faible|insuffisant)|faible debit|delivery is (?:reduced|re- ?duced)|reduced (?:flow|delivery)',
        'demarrage': r'ne demarre pas|does not start|will not start|pas de demarrage',
        'protection': r'protec\w* (?:thermique|is triggered)|thermal protector|fuses (?:blow|are blown)|fusibles? (?:sautent|grillent)',
}


def categorie_symptome(texte):
    """Vocabulaire FR/EN des symptômes pris en charge ; ambiguïté => aucun choix."""
    t = normaliser(texte)
    trouves = [nom for nom, motif in REGLES_SYMPTOMES.items() if re.search(motif, t)]
    return trouves[0] if len(trouves) == 1 else None


def est_demande_depannage(question):
    t = normaliser(question)
    return (any(re.search(motif, t) for motif in REGLES_SYMPTOMES.values())
            or bool(re.search(r'\b(?:depannage|panne|dysfonctionnement|symptome|anomalie|vibre|fuite)\b', t)))


def lire_ligne(contenu):
    match = re.fullmatch(r'Symptôme : ([^\n]+)\nCauses et solutions : ([^\n]+)\nDocument : ([^\n]+)\nPage PDF : (\d+)', contenu)
    if not match:
        return None
    symptome, solutions, document, page = match.groups()
    return symptome, solutions, document, int(page)


def lignes_correspondantes(question, passages, document):
    categorie = categorie_symptome(question)
    if categorie is None:
        return []
    lignes = []
    for passage in passages:
        nom, page, nature, contenu, _ = passage
        ligne = lire_ligne(contenu) if nature == 'tableau' else None
        if (ligne and nom == document and ligne[2:] == (document, page)
                and categorie_symptome(ligne[0]) == categorie):
            if passage[:4] not in [p[:4] for p in lignes]:
                lignes.append(passage)
    return lignes
