"""Audit local reproductible des réponses de l’API sur le pilote Goulds."""
import argparse
from getpass import getpass
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PDF = Path("documents/manuel-maintenance-Goulds-e-HM.pdf")
SHA = "518bcc3e0f1bff07e7c1132e8f7539c47a703a02e0086c9e73c4667a80a3a695"
DOCUMENT = f"{PDF.stem}-{SHA[:12]}.pdf"
QUESTIONS = {
    "pieces": "Selon la section Spare parts, quelles pièces faut-il utiliser ? Cite la page du PDF.",
    "prix": "Quel est le prix exact en euros de la pompe e-HM en 2026 ? Si le manuel ne le donne pas, indique-le.",
    "commande": "Quelles informations fournir pour commander des pièces de rechange ? Cite la page PDF.",
    "absence": "Que vérifier si la pompe démarre sans débiter de liquide ?",
    "reduit": "Que vérifier si le débit est réduit ?",
    "table": "Quelles colonnes contient le tableau de la page 7 ? Indique si le titre est absent de l’extrait.",
    "table_abs": "Présente le tableau de la page 99 du PDF.",
    "image_abs": "Décris la figure de la page PDF 2.",
    "voyant": "Que signifie le voyant orange de la pompe Goulds e-HM ?",
    "faux": "Le manuel confirme-t-il que le code erreur fictif ZXQ-987 signifie une surchauffe ? Cite le passage ou indique que cette information est absente.",
}
# Page, nature, ancre dans la source, groupes de termes attendus en réponse.
ATTENDUS = {
    "pieces": (3, "texte", "only use original spare parts", [r"origine|origin(al|aux)", r"piece|parts"]),
    "commande": (7, "texte", "exact pump type and identification code",
                 [r"type|modele", r"code.{0,20}identification"]),
    "absence": (7, "tableau", "does not deliver any liquid", [r"suction", r"primed"]),
    "reduit": (7, "tableau", "delivery is reduced", [r"restrictions", r"rotation", r"primed"]),
    "table": (7, "tableau", "symptome :", [r"symptome", r"causes et solutions", r"titre absent"]),
}


def normaliser(texte):
    texte = unicodedata.normalize("NFKD", texte.lower())
    return " ".join("".join(c for c in texte if not unicodedata.combining(c)).split())


def sources_pdf(pdf):
    from indexer_document import preparer_extraits
    from lecture_document import lire_document

    if hashlib.sha256(pdf.read_bytes()).hexdigest() != SHA:
        raise ValueError("Version du manuel incompatible avec les références")
    _, passages, _ = lire_document(pdf)
    return {(page, nature, contenu[:6000]) for page, nature, contenu
            in preparer_extraits(passages, DOCUMENT)}


def verifier(cas, resultat, sources):
    """Signaler les écarts vérifiables. La revue du sens reste indispensable."""
    texte = normaliser(resultat["reponse"])
    citations = resultat["citations"]
    alertes = []
    if not texte or texte == normaliser(QUESTIONS[cas]):
        alertes.append("réponse vide ou répétée")
    if resultat.get("brouillon"):
        alertes.append("brouillon non demandé")
    for c in citations:
        if c["document"] != DOCUMENT:
            alertes.append("document inattendu")
        elif c["type"] == "image":
            alertes.append("description automatique à vérifier visuellement")
        elif (c["page"], c["type"], c["extrait"]) not in sources:
            alertes.append("citation non reproduite depuis le PDF")
    if cas in ATTENDUS:
        page, nature, ancre, motifs = ATTENDUS[cas]
        if not citations:
            alertes.append("citation manquante")
        for c in citations:
            if (c["page"], c["type"]) != (page, nature) or ancre not in normaliser(c["extrait"]):
                alertes.append("citation hors cible")
        if not all(re.search(m, texte) for m in motifs):
            alertes.append("élément attendu absent")
        if cas in ("absence", "reduit") and citations:
            solutions = citations[0]["extrait"].partition("Causes et solutions : ")[2].split("\n")[0]
            if not solutions or resultat["reponse"].split("\n\n", 1)[-1].strip() != solutions.strip():
                alertes.append("écart avec la ligne de dépannage")
    else:
        if citations:
            alertes.append("citation à examiner sur question sans preuve")
        if not re.search(r"aucun|ne .{0,80}(?:pas|plus)|impossible|insuffisan|absen|indisponible|introuvable", texte):
            alertes.append("abstention non détectée")
        if cas == "voyant":
            precision = normaliser(resultat.get("clarification") or "")
            if not precision or re.search(r"\b(?:fabricant|modele)\b", precision):
                alertes.append("clarification absente ou identification redemandée")
        if cas == "prix" and re.search(r"\d[\d., ]*(?:€|euros?\b)", texte):
            alertes.append("montant sans preuve")
    return list(dict.fromkeys(alertes))


def collecter(dossier):
    dossier.mkdir(mode=0o700, parents=True, exist_ok=False)
    cle = getpass("Clé locale MaintiDoc : ")

    def appeler(route, donnees=None):
        req = Request("http://127.0.0.1:8000/" + route, donnees, {"Authorization": "Bearer " + cle})
        with urlopen(req, timeout=240) as rep:
            return json.load(rep)

    if DOCUMENT not in appeler("documents")["documents"]:
        raise ValueError("Manuel versionné absent de la liste des documents accessibles")
    for cas, question in QUESTIONS.items():
        donnees = urlencode(dict(document=DOCUMENT, question=question)).encode()
        try:
            resultat = appeler("ask", donnees)
        except TimeoutError:
            print(cas, "délai dépassé", flush=True)
            continue
        (dossier / f"{cas}.json").write_text(json.dumps(resultat, ensure_ascii=False))
        print(cas, "collecté", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dossier", type=Path)
    parser.add_argument("--collecter", action="store_true")
    args = parser.parse_args()
    if args.collecter:
        collecter(args.dossier)
    sources = sources_pdf(PDF)
    erreurs = 0
    for cas in QUESTIONS:
        fichier = args.dossier / f"{cas}.json"
        if fichier.exists():
            alertes = verifier(cas, json.loads(fichier.read_text()), sources)
        else:
            alertes = ["résultat manquant"]
        erreurs += bool(alertes)
        print(cas, ", ".join(alertes) or "contrôles automatiques réussis, sens à vérifier")
    raise SystemExit(int(erreurs > 0))


if __name__ == "__main__":
    main()
