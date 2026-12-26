import pytest

from connexion_locale import jeton_local


def test_connexion_locale_desactivee_par_defaut(monkeypatch):
    monkeypatch.delenv('MAINTIDOC_LOCAL_USER', raising=False)
    assert jeton_local('127.0.0.1') is None


def test_identite_locale_selectionnee(identites, monkeypatch):
    monkeypatch.setenv('MAINTIDOC_LOCAL_USER', 'alice')
    assert jeton_local('127.0.0.1') == 'test-alice'


@pytest.mark.parametrize('adresse', ['0.0.0.0', '', None, '192.168.1.10'])
def test_connexion_automatique_refuse_reseau(identites, monkeypatch, adresse):
    monkeypatch.setenv('MAINTIDOC_LOCAL_USER', 'alice')
    with pytest.raises(ValueError, match='localhost'):
        jeton_local(adresse)


def test_aucune_identite_de_secours(identites, monkeypatch):
    monkeypatch.setenv('MAINTIDOC_LOCAL_USER', 'inconnu')
    with pytest.raises(ValueError, match='introuvable'):
        jeton_local('127.0.0.1')
