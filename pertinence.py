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
