"""Compare les modèles Ollama installés aux empreintes de la démo."""
import json
from pathlib import Path

import ollama

attendus = json.loads(Path(__file__).resolve().parents[1].joinpath('modeles.lock.json').read_text())['ollama']
observes = {m.model: m.digest for m in ollama.list().models}
ecarts = [nom for nom, digest in attendus.items() if observes.get(nom) != digest]
if ecarts:
    raise SystemExit('Modèles absents ou modifiés : '+', '.join(ecarts))
print('Les trois modèles Ollama correspondent aux empreintes de la démonstration.')
