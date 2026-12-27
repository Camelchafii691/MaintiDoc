from types import SimpleNamespace
import asyncio
from unittest.mock import AsyncMock
import pytest
import bot_telegram as bot
from bot_telegram import cle_utilisateur


def test_compte_telegram_autorise():
    u = SimpleNamespace(effective_chat=SimpleNamespace(type='private'), effective_user=SimpleNamespace(id=42))
    c = SimpleNamespace(bot_data={'identites': {'42': 'cle-personnelle'}})
    assert cle_utilisateur(u, c) == 'cle-personnelle'
    c.bot_data['identites'] = {}
    with pytest.raises(PermissionError):
        cle_utilisateur(u, c)
    c.bot_data['identites'] = {'42': 'cle-personnelle'}
    u.effective_chat.type = 'group'
    with pytest.raises(PermissionError):
        cle_utilisateur(u, c)


def brouillon(statut='en_attente_validation', identifiant='abc123'):
    return {'id': identifiant, 'revision': 'revision1', 'equipment_id': 'POMPE-01',
            'title': 'Test', 'description': 'Constat de démonstration', 'status': statut,
            'ticket_id': 4 if statut in ('cree', 'ticket_existant') else None}


def test_brouillon_en_attente_propose_actions_apres_affichage():
    message = SimpleNamespace(reply_text=AsyncMock())
    context = SimpleNamespace(user_data={})
    b = brouillon()
    asyncio.run(bot.afficher(message, context, b))
    texte = '\n'.join(c.args[0] for c in message.reply_text.call_args_list)
    assert '/approve abc123' in texte and '/cancel abc123' in texte
    assert context.user_data['brouillon'] == b


@pytest.mark.parametrize('statut', ['cree', 'annule', 'ticket_existant', 'approuve'])
@pytest.mark.parametrize('imbrique', [False, True])
def test_brouillon_termine_ne_propose_plus_actions(statut, imbrique):
    message = SimpleNamespace(reply_text=AsyncMock())
    context = SimpleNamespace(user_data={'document': 'manuel.pdf', 'brouillon': brouillon()})
    b = brouillon(statut)
    resultat = {'reponse': 'Résultat', 'citations': [], 'brouillon': b} if imbrique else b
    asyncio.run(bot.afficher(message, context, resultat))
    texte = '\n'.join(c.args[0] for c in message.reply_text.call_args_list)
    assert '/approve' not in texte and '/cancel' not in texte
    assert 'brouillon' not in context.user_data
    assert context.user_data['document'] == 'manuel.pdf'
    if b['ticket_id'] is not None:
        assert 'Ticket associé : 4' in texte


def test_consulter_brouillon_termine_conserve_autre_brouillon_en_attente():
    message = SimpleNamespace(reply_text=AsyncMock())
    autre = brouillon(identifiant='autre123')
    context = SimpleNamespace(user_data={'brouillon': autre})
    asyncio.run(bot.afficher(message, context, brouillon('annule')))
    assert context.user_data['brouillon'] == autre


@pytest.mark.parametrize('commande', ['/start', '/documents', '/ask question',
                                     '/history POMPE-01', '/create_ticket', '/approve abc123'])
def test_compte_non_autorise_refuse_avant_appel_api(monkeypatch, commande):
    def interdit(*args, **kwargs):
        raise AssertionError('Aucun accès API pour un compte non autorisé.')
    monkeypatch.setattr(bot, 'appeler', interdit)
    message = SimpleNamespace(text=commande, reply_text=AsyncMock())
    update = SimpleNamespace(effective_chat=SimpleNamespace(type='private'),
                             effective_user=SimpleNamespace(id=999), effective_message=message)
    context = SimpleNamespace(bot_data={'identites': {'42': 'cle-personnelle'}}, user_data={}, args=[])
    asyncio.run(bot.commande(update, context))
    message.reply_text.assert_awaited_once_with('Compte Telegram non autorisé.')


def test_photo_non_autorisee_refuse_avant_telechargement(monkeypatch):
    def interdit(*args, **kwargs):
        raise AssertionError('Aucun accès API pour une photo non autorisée.')
    monkeypatch.setattr(bot, 'appeler', interdit)
    photo = SimpleNamespace(file_size=10, get_file=AsyncMock())
    message = SimpleNamespace(photo=[photo], reply_text=AsyncMock())
    update = SimpleNamespace(effective_chat=SimpleNamespace(type='private'),
                             effective_user=SimpleNamespace(id=999), effective_message=message)
    context = SimpleNamespace(bot_data={'identites': {}}, user_data={'document': 'manuel.pdf'})
    asyncio.run(bot.photographie(update, context))
    message.reply_text.assert_awaited_once_with('Compte Telegram non autorisé.')
    photo.get_file.assert_not_awaited()


def test_approbation_locale_brouillon_termine_refuse_sans_api(monkeypatch):
    def interdit(*args, **kwargs):
        raise AssertionError('Un brouillon terminé ne doit pas être approuvé.')
    monkeypatch.setattr(bot, 'appeler', interdit)
    message = SimpleNamespace(text='/approve abc123', reply_text=AsyncMock())
    update = SimpleNamespace(effective_chat=SimpleNamespace(type='private'),
                             effective_user=SimpleNamespace(id=42), effective_message=message)
    context = SimpleNamespace(bot_data={'identites': {'42': 'cle-personnelle'}},
                              user_data={'brouillon': brouillon('cree')}, args=['abc123'])
    asyncio.run(bot.commande(update, context))
    message.reply_text.assert_awaited_once_with('Ce brouillon n’est plus en attente de validation.')
