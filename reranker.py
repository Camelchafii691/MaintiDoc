"""Reranking optionnel : aucun téléchargement implicite en mode désactivé."""
import os
from functools import lru_cache
from pathlib import Path

INITIAL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
INITIAL_REVISION = "1427fd652930e4ba29e8149678df786c240d8825"


@lru_cache(maxsize=2)
def charger(modele):
    from sentence_transformers import CrossEncoder
    return CrossEncoder(modele, revision=INITIAL_REVISION if modele == INITIAL else None,
                        max_length=512, device="cpu",
                        local_files_only=modele != INITIAL or os.getenv("HF_HUB_OFFLINE") == "1")


def reclasser_passages(question, passages, limite=3, *, mode=None):
    mode = mode or os.getenv("MAINTIDOC_RERANKER", "none")
    if mode not in ("none", "initial", "adapted"):
        raise ValueError("MAINTIDOC_RERANKER : none, initial ou adapted.")
    if not passages or mode == "none":
        return passages[:limite]
    modele = INITIAL if mode == "initial" else os.getenv("MAINTIDOC_RERANKER_PATH", "models/reranker-maintidoc")
    if mode == "adapted" and not Path(modele).is_dir():
        raise ValueError("Reranker adapté absent. Entraîne-le ou sélectionne none/initial.")
    scores = charger(modele).predict([(question, p[3]) for p in passages],
                                     batch_size=4, show_progress_bar=False)
    return [p for _, p in sorted(zip(scores, passages, strict=True), key=lambda x: float(x[0]), reverse=True)][:limite]
