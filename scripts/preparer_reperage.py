"""Construire localement un lot de recherche de cooccurrences dans les manuels."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import re
import tempfile

import pymupdf

from preparer_dataset import cle_texte, controler, empreinte

BASE = Path("resultats/datasets")
PILOTE = BASE / "reranker-v1"
EXTENSION = BASE / "extension-documentaire-01"
SORTIE = BASE / "reranker-reperage-v2"


def lire(path):
    return json.loads(path.read_text())


def passages(doc):
    fichier = Path(doc["local_path"])
    sha = doc["inspection"]["sha256"]
    if empreinte(fichier.read_bytes()) != sha:
        raise ValueError(f"Version inattendue de {fichier.name}")
    with pymupdf.open(fichier) as pdf:
        for page in pdf:
            for x0, y0, x1, y1, contenu, numero, nature in page.get_text("blocks"):
                texte = " ".join(contenu.split())
                if nature or not 95 <= len(texte) <= 600 or len(texte.split()) < 16:
                    continue
                if sum(c.isalpha() for c in texte) < len(texte) * .6 or "..." in texte:
                    continue
                yield dict(id=f"{doc['id']}-{page.number+1}-{numero}", document=fichier.name,
                           page=page.number+1, text=texte, type="texte", source_sha256=sha,
                           document_group=doc["similarity_group"], text_sha256=empreinte(texte.encode()),
                           source_regions=[[x0, y0, x1, y1]], source_selector={"block": numero})


def expressions(texte):
    mots = re.findall(r"[^\W\d_]+", texte, flags=re.UNICODE)
    return {mot.casefold() for mot in mots if len(mot) >= 5}


def exemples(doc, split, date):
    blocs = list(passages(doc))
    index = defaultdict(set)
    termes = [expressions(b["text"]) for b in blocs]
    for i, mots in enumerate(termes):
        for mot in mots:
            index[mot].add(i)
    for i, positif in enumerate(blocs):
        # Deux termes attestés séparément ailleurs, ensemble dans un seul bloc retenu.
        mots = sorted((m for m in termes[i] if len(index[m]) > 1),
                      key=lambda m: (len(index[m]), -len(m), m))
        choix = next(((a, b) for j, a in enumerate(mots) for b in mots[j+1:]
                      if a not in b and b not in a and index[a] & index[b] == {i}), None)
        if not choix:
            continue
        a, b = choix
        autres = (index[a] | index[b]) - {i}
        n = max(autres, key=lambda k: (len(termes[i] & termes[k]), -k))
        candidats = [dict(positif, relevance=1), dict(blocs[n], relevance=0)]
        question = f"Quel passage du manuel mentionne à la fois « {a} » et « {b} » ?"
        for c in candidats:
            if int({a, b} <= expressions(c["text"])) != c["relevance"]:
                raise ValueError(question)
        revue = dict(approved=True, reviewer="contrôle automatique de cooccurrence v2",
                     reviewer_type="automatic_exact_terms", expert_review=False,
                     reviewed_at_utc=date, terms=[a, b], query_sha256=empreinte(question.encode()),
                     candidate_hashes={c["id"]: c["text_sha256"] for c in candidats})
        yield dict(id="rep-"+positif["id"], query=question, split=split, verified=True,
                   reviewer=revue["reviewer"], human_reviewed=False, verification=revue,
                   candidates=candidats)


def main():
    if SORTIE.exists():
        raise FileExistsError(SORTIE)
    date = datetime.now(timezone.utc).isoformat()
    catalogue = lire(Path("corpus/catalogue.json"))["documents"]
    documents = lire(PILOTE/"manifest.json")["documents"]
    ensembles = {}
    for split in ("train", "validation", "test"):
        dossier = PILOTE if split == "test" else EXTENSION
        ensembles[split] = [json.loads(l) for l in (dossier/f"{split}.jsonl").read_text().splitlines()]
    questions = {cle_texte(x["query"]) for lot in ensembles.values() for x in lot}
    textes = {cle_texte(c["text"]) for lot in ensembles.values() for x in lot for c in x["candidates"]}
    index_phrases = defaultdict(set)
    def phrases(texte):
        mots = texte.split()
        return {tuple(mots[i:i+5]) for i in range(len(mots)-4)}
    for texte in textes:
        for phrase in phrases(texte):
            index_phrases[phrase].add(texte)
    def trop_proche(texte):
        source = phrases(texte)
        voisins = Counter(t for phrase in source for t in index_phrases[phrase])
        return any(n >= .8 * min(len(source), len(phrases(t))) for t, n in voisins.items())
    lots = defaultdict(list)
    rng = random.Random(42)
    for doc in catalogue:
        split = doc["dataset_split"]
        if split == "test":
            continue
        if split == "unassigned":
            split = "validation" if doc["id"] in {"goulds-hsc-im008r04", "goulds-1310-90002801-v3", "goulds-npo-im012r06"} else "train"
        if split not in ("train","validation"):
            raise ValueError(split)
        sha = doc["inspection"]["sha256"]
        nom = next((k for k,v in documents.items() if v["sha256"] == sha), doc["id"])
        documents[nom] = dict(path=doc["local_path"], split=split, sha256=sha, group=doc["similarity_group"])
        for x in ensembles[split]:
            for c in x["candidates"]:
                if c["source_sha256"] == sha:
                    c["document_group"] = doc["similarity_group"]
        pool = list(exemples(doc, split, date))
        rng.shuffle(pool)
        lots[split].append(pool)
    for split, cible in (("validation", 160), ("train", 640)):
        while len(ensembles[split]) < cible:
            if not any(lots[split]):
                raise ValueError((split,len(ensembles[split])))
            for pool in lots[split]:
                if not pool or len(ensembles[split]) == cible:
                    continue
                x = pool.pop()
                q = cle_texte(x["query"])
                extraits = {cle_texte(c["text"]) for c in x["candidates"]}
                if q in questions or extraits & textes or any(trop_proche(t) for t in extraits):
                    continue
                questions.add(q)
                for extrait in extraits:
                    for phrase in phrases(extrait):
                        index_phrases[phrase].add(extrait)
                textes.update(extraits)
                rng.shuffle(x["candidates"])
                ensembles[split].append(x)
    controles = controler(ensembles)
    manifeste = dict(schema_version=1, generated_at_utc=date, documents=documents, checks=controles,
                     rights=dict(local_use_only=True, redistribution_authorized=False,
                                 evidence="Autorisation locale déclarée par l’utilisateur pour les 30 manuels"),
                     splits={}, files={}, expert_review=False)
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        dossier = Path(tmp)/"dataset"
        dossier.mkdir(mode=0o700)
        for split, lignes in ensembles.items():
            f = dossier/f"{split}.jsonl"
            f.write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in lignes))
            if split == "test":
                f.write_bytes((PILOTE/f.name).read_bytes())
            manifeste["files"][f.name] = empreinte(f.read_bytes())
            manifeste["splits"][split] = dict(examples=len(lignes),
                candidate_pairs=sum(len(x["candidates"]) for x in lignes),
                provenance=Counter(x["verification"]["reviewer_type"] for x in lignes),
                documents=Counter(x["candidates"][0]["document"] for x in lignes))
        (dossier/"manifest.json").write_text(json.dumps(manifeste,ensure_ascii=False,indent=2)+"\n")
        dossier.rename(SORTIE)
    print(controles)


if __name__ == "__main__":
    main()
