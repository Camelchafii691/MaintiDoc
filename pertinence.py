"""Conserver le sujet explicitement demandé dans les sources de génération."""
import re

from depannage import normaliser


def est_sommaire(texte):
    return (bool(re.match(r"\s*(?:table of contents|sommaire)\b", texte, re.IGNORECASE))
            or len(re.findall(r"\.{5,}\s*\d+", texte)) >= 2)


def intitules_section(question):
    t = normaliser(question)
    match = re.search(r'\b(?:section|rubrique|chapitre)\s+[«"\']?([^,?;:\n»"\']+)', t)
    intitules = []
    if match:
        titre = re.split(r'\s+(?:du manuel|dans le|of the|from the|quelles?|quels?|which|what|how)\b', match[1])[0].strip()
        if titre:
            intitules.append(titre)
    # Le même sujet peut être demandé en français pour un manuel anglais.
    if re.search(r'spare parts|pieces (?:de rechange|detachees|d.origine)', t):
        intitules.extend(['spare parts', 'pieces de rechange', 'pieces detachees'])
    return list(dict.fromkeys(intitules))


def correspond_section(contenu, intitules):
    t = normaliser(contenu)
    return any(re.search(r'(?<!\w)' + re.escape(titre) + r'(?!\w)', t) for titre in intitules)


def selectionner_section(question, passages):
    intitules = intitules_section(question)
    if not intitules:
        return passages
    candidats = [p for p in passages if p[2] in {'texte', 'tableau'} and correspond_section(p[3], intitules)]
    if not re.search(r'sommaire|table of contents|plan du document', question, re.IGNORECASE):
        candidats = [p for p in candidats if not est_sommaire(p[3])]
    def contient_titre(contenu):
        t = normaliser(contenu)
        return any(re.search(r'(?:^|(?<!\w)\d+(?:\.\d+)*\s+)' + re.escape(titre) + r'(?!\w)', t)
                   for titre in intitules)
    # Une mention incidente (par exemple demander des pièces au SAV) ne doit
    # pas concurrencer la section explicitement retrouvée.
    sections = [p for p in candidats if contient_titre(p[3])]
    return sections or candidats


# Synonymes pour les manuels anglophones. Ne jamais injecter de réponses,
# de références de produits ou de numéros de page dans la recherche.
LEXIQUE_TECHNIQUE = (
    (r"\bauto[ -]?amorc(?:antes?|ants?|age)\b", "self priming"),
    (r"\b(?:conception|construction)\b", "design"),
    (r"\broues?\b", "impeller"),
    (r"\bsolides?\b", "solids"),
    (r"\b(?:bloqu\w*|blocage|colmat\w*)\b", "clogged"),
    (r"\bnettoy(?:age|er)\b", "cleaning"),
    (r"\bliquides?\b", "liquids"),
)


def termes_techniques(question):
    """Conserver le français et ajouter les équivalents pour la recherche seule."""
    texte = normaliser(question)
    if re.search(r"\b(?:sommaire|table of contents|plan du document)\b", texte):
        return []
    return [anglais for motif, anglais in LEXIQUE_TECHNIQUE if re.search(motif, texte)]


def enrichir_requete(question):
    texte = normaliser(question).replace("-", " ")
    termes = [mot for mot in termes_techniques(question)
              if not re.search(r"\b" + mot + r"\b", texte)]
    return question + " " + " ".join(termes) if termes else question


def prioriser_termes(question, passages):
    """Faire remonter les correspondances précises en conservant les distances."""
    termes = termes_techniques(question)
    if not termes:
        return passages

    def correspondance(passage):
        contenu = normaliser(passage[3]).replace("-", " ")
        trouves = [mot for mot in termes if re.search(r"\b" + mot + r"\b", contenu)]
        # Un terme isolé comme "design" est insuffisant.
        return sum(len(mot.split()) for mot in trouves) >= 2 and not est_sommaire(passage[3])

    return sorted(passages, key=correspondance, reverse=True)
