from langchain_core.messages import AIMessage, ToolMessage

from schemas import GenerationDocumentaire


def test_generation_publique_depuis_sources_uniquement(identites, monkeypatch):
    import agent_maintenance as a
    class Formateur:
        def invoke(self, messages):
            texte = str(messages)
            assert 'TEXTE_INTERMEDIAIRE_A_NE_PAS_TRANSMETTRE' not in texte
            assert 'source_id' in texte and 'Pièces d’origine' in texte
            return GenerationDocumentaire(reponse='Utilise des pièces d’origine.', sources=[1])
    class Modele:
        def with_structured_output(self, *args, **kwargs):
            return Formateur()
    class Agent:
        def invoke(self, *args, **kwargs):
            return {'messages': [ToolMessage(content='Historique de démonstration', tool_call_id='1', name='consulter_historique'),
                                 AIMessage(content='TEXTE_INTERMEDIAIRE_A_NE_PAS_TRANSMETTRE')]}
    monkeypatch.setattr(a, 'ChatOllama', lambda **kwargs: Modele())
    monkeypatch.setattr(a, 'create_agent', lambda **kwargs: Agent())
    monkeypatch.setattr(a, 'rechercher', lambda *args, **kwargs: [('manuel.pdf', 3, 'texte', 'Pièces d’origine', .1)])
    r = a.repondre('Quelles pièces utiliser ?', 'manuel.pdf', 'test-alice')
    assert r.reponse == 'Utilise des pièces d’origine.' and r.citations[0].page == 3


def test_description_visuelle_vide_signalee(monkeypatch):
    from io import BytesIO
    from types import SimpleNamespace
    from PIL import Image
    import pytest
    import vision
    image = BytesIO()
    Image.new('RGB', (3, 3)).save(image, format='PNG')
    monkeypatch.setattr(vision.ollama, 'generate', lambda **kwargs: SimpleNamespace(response=''))
    with pytest.raises(ValueError, match='description'):
        vision.analyser_photo(image.getvalue())
