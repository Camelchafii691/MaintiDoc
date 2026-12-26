"""Client partagé : les clés sont transmises au backend, jamais au LLM."""
import os
import httpx


def appeler(method, chemin, jeton, **kwargs):
    url = os.getenv('MAINTIDOC_API_URL', 'http://127.0.0.1:8000').rstrip('/')
    with httpx.Client(base_url=url, headers={'Authorization': f'Bearer {jeton}'}, timeout=600) as client:
        reponse = client.request(method, chemin, **kwargs)
    if reponse.is_error:
        try:
            detail = reponse.json().get('detail', 'Erreur du backend.')
        except ValueError:
            detail = 'Backend indisponible.'
        raise ValueError(f'{reponse.status_code} · {detail}')
    return reponse.json()
