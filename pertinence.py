"""Conserver le sujet explicitement demandé dans les sources de génération."""
import re

from depannage import normaliser


def est_sommaire(texte):
    return (bool(re.match(r"\s*(?:table of contents|sommaire)\b", texte, re.IGNORECASE))
            or len(re.findall(r"\.{5,}\s*\d+", texte)) >= 2)


FIGURE = re.compile(r"\b(?:fig(?:ure)?\.?|schema)\s*(?:n[°ºo]\s*)?(\d+(?:[.-]\d+)*[a-z]?)\b")
PIECES = r"\b(?:pieces? (?:de rechange|detachees?|d.origine)|(?:spare|replacement) parts?)\b"


def numero_figure(question):
    texte = normaliser(question)
    if re.search(r"sommaire|table of contents|plan du document", texte):
        return None
    numeros = FIGURE.findall(texte)
    if len(numeros) != 1 or re.search(r"\d\s*(?:et|a|and|to|,)\s*\d", texte):
        return None
    return numeros[0]


def demande_commande(question):
    texte = normaliser(question)
    return bool(re.search(PIECES, texte) and re.search(
        r"\b(?:commander|commande|order|ordering|requesting)\b", texte))


def correspond_commande(contenu):
    texte = re.sub(r"-\s+", "", normaliser(contenu))
    return bool(re.search(r"\b(?:part numbers?|parts list|numero de piece|reference des pieces)\b", texte)
                or (re.search(PIECES, texte) and re.search(
                    r"\b(?:order|ordering|requesting|commander|commande)\b", texte)))


def intitules_section(question):
    t = normaliser(question)
    match = re.search(r'\b(?:section|rubrique|chapitre)\s+[«"\']?([^,?;:\n»"\']+)', t)
    intitules = []
    if match:
        titre = re.split(r'\s+(?:du manuel|dans le|of the|from the|quelles?|quels?|which|what|how)\b', match[1])[0].strip()
        if titre:
            intitules.append(titre)
    # Le même sujet peut être demandé en français pour un manuel anglais.
    if demande_commande(question):
        intitules.append("ordering spare parts")
    if re.search(PIECES, t):
        intitules.extend(['spare parts', 'pieces de rechange', 'pieces detachees', 'replacement parts'])
    return list(dict.fromkeys(intitules))


def correspond_section(contenu, intitules):
    t = normaliser(contenu)
    return any(re.search(r'(?<!\w)' + re.escape(titre) + r'(?!\w)', t) for titre in intitules)


def selectionner_section(question, passages):
    numero = numero_figure(question)
    if numero:
        passages = [p for p in passages if p[2] in {"texte", "tableau"}
                    and not est_sommaire(p[3]) and numero in FIGURE.findall(normaliser(p[3]))]
    if demande_commande(question):
        return [p for p in passages if p[2] in {"texte", "tableau"}
                and not est_sommaire(p[3]) and correspond_commande(p[3])]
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
