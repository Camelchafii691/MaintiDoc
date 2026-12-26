from types import SimpleNamespace
import pytest
from bot_telegram import cle_utilisateur


def test_compte_telegram_autorise():
    u = SimpleNamespace(effective_chat=SimpleNamespace(type='private'), effective_user=SimpleNamespace(id=42))
    c = SimpleNamespace(bot_data={'identites': {'42': 'cle-personnelle'}})
    assert cle_utilisateur(u, c) == 'cle-personnelle'
    c.bot_data['identites'] = {}
    with pytest.raises(PermissionError):
        cle_utilisateur(u, c)
    u.effective_chat.type = 'group'
    with pytest.raises(PermissionError):
        cle_utilisateur(u, c)
