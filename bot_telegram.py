"""Client Telegram privé relié au backend ; identités configurées hors des messages."""
import asyncio
import json
import os
from pathlib import Path
from telegram.ext import Application, CommandHandler, MessageHandler, filters
from client_api import appeler


def cle_utilisateur(update, context):
    if update.effective_chat.type != 'private':
        raise PermissionError('Utilise une conversation privée.')
    cle = context.bot_data['identites'].get(str(update.effective_user.id))
    if not cle:
        raise PermissionError('Compte Telegram non autorisé.')
    return cle


async def texte(message, contenu):
    for debut in range(0, len(contenu), 3500):
        await message.reply_text(contenu[debut:debut+3500])


async def afficher(message, context, resultat):
    b = resultat.get('brouillon') or (resultat if 'revision' in resultat else None)
    if 'reponse' in resultat:
        contenu = resultat['reponse']+'\n'+'\n'.join(f"{c['document']} · page {c['page']}" for c in resultat['citations'])
        contenu += '\n'+'\n'.join(resultat.get('incertitudes', []))
        if resultat.get('clarification'):
            contenu += '\n'+resultat['clarification']
        await texte(message, contenu)
    else:
        await texte(message, json.dumps(resultat, ensure_ascii=False, indent=2))
    if b:
        contenu = (f"Brouillon {b['id']}\nÉquipement : {b['equipment_id']}\n"
                   f"Titre : {b['title']}\n{b['description']}\nStatut : {b['status']}")
        en_attente = b['status'] == 'en_attente_validation'
        if en_attente:
            contenu += (f"\nPour approuver ce contenu exact : /approve {b['id']}"
                        f"\nPour annuler : /cancel {b['id']}")
        elif b.get('ticket_id') is not None:
            contenu += f"\nTicket associé : {b['ticket_id']}"
        await texte(message, contenu)
        if en_attente:
            context.user_data['brouillon'] = b
        elif context.user_data.get('brouillon', {}).get('id') == b['id']:
            # Une ancienne révision affichée ne doit plus proposer d'approbation.
            context.user_data.pop('brouillon', None)


async def commande(update, context):
    m = update.effective_message
    try:
        jeton = cle_utilisateur(update, context)
        nom = m.text.split()[0].split('@')[0].removeprefix('/')
        args = ' '.join(context.args or [])
        async def api(method, chemin, **kwargs):
            return await asyncio.to_thread(appeler, method, chemin, jeton, **kwargs)
        if nom == 'start':
            await api('GET', '/me')
            await m.reply_text('MaintiDoc · maintenance simulée\n/documents\n/use nom.pdf\n/ask question\nEnvoie une photo avec une question en légende.\n/history POMPE-01\n/tickets POMPE-01\n/create_ticket POMPE-01 | Titre | Constat\n/draft identifiant\n/approve identifiant\n/cancel identifiant')
            return
        if nom == 'documents':
            r = await api('GET', '/documents')
        elif nom == 'use':
            if args not in (await api('GET', '/documents'))['documents']:
                raise ValueError('Choisis un document renvoyé par /documents.')
            context.user_data['document'] = args
            r = {'document': args}
        elif nom in ('history', 'tickets'):
            if not args or '/' in args:
                raise ValueError(f'Exemple : /{nom} POMPE-01')
            r = await api('GET', f"/equipment/{args}/{'history' if nom == 'history' else 'tickets'}")
        elif nom == 'ask':
            document = context.user_data.get('document')
            if not document or not args:
                raise ValueError('Sélectionne /use nom.pdf puis /ask ta question.')
            r = await api('POST', '/ask', data={'question': args, 'document': document})
        elif nom == 'create_ticket':
            morceaux = [x.strip() for x in args.split('|', 2)]
            if len(morceaux) != 3:
                raise ValueError('/create_ticket POMPE-01 | Titre | Constat')
            r = await api('POST', '/drafts', json=dict(zip(('equipment_id', 'title', 'description'), morceaux)))
        elif nom in ('draft', 'approve', 'cancel'):
            if not args.isalnum():
                raise ValueError('Identifiant du brouillon attendu.')
            if nom == 'draft':
                r = await api('GET', f'/drafts/{args}')
            elif nom == 'cancel':
                r = await api('POST', f'/drafts/{args}/cancel')
            else:
                b = context.user_data.get('brouillon')
                if not b or b['id'] != args:
                    raise ValueError('Relis d’abord le contenu exact avec /draft identifiant.')
                if b.get('status') != 'en_attente_validation':
                    raise ValueError('Ce brouillon n’est plus en attente de validation.')
                r = await api('POST', f'/drafts/{args}/approve', json={'revision': b['revision'], 'confirmed': True})
        else:
            return
        await afficher(m, context, r)
    except (PermissionError, ValueError) as erreur:
        await m.reply_text(str(erreur))
    except Exception:
        await m.reply_text('MaintiDoc est temporairement indisponible.')


async def photographie(update, context):
    m = update.effective_message
    try:
        jeton = cle_utilisateur(update, context)
        document = context.user_data.get('document')
        if not document:
            raise ValueError('Sélectionne un document avec /use nom.pdf.')
        if m.photo[-1].file_size and m.photo[-1].file_size > 8*1024*1024:
            raise ValueError('Photo supérieure à 8 Mo.')
        fichier = await m.photo[-1].get_file()
        donnees = bytes(await fichier.download_as_bytearray())
        r = await asyncio.to_thread(appeler, 'POST', '/ask', jeton,
            data={'question': m.caption or 'Décris la photo et retrouve les références sans garantir de diagnostic.', 'document': document},
            files={'photo': ('photo.jpg', donnees, 'image/jpeg')})
        await afficher(m, context, r)
    except (PermissionError, ValueError) as erreur:
        await m.reply_text(str(erreur))
    except Exception:
        await m.reply_text('L’analyse de la photo est temporairement indisponible.')


def main():
    identites = json.loads(Path(os.environ['MAINTIDOC_TELEGRAM_IDENTITIES_FILE']).read_text())
    application = Application.builder().token(os.environ['MAINTIDOC_TELEGRAM_TOKEN']).build()
    application.bot_data['identites'] = identites
    prive = filters.ChatType.PRIVATE
    for nom in ('start', 'documents', 'use', 'ask', 'history', 'tickets', 'create_ticket', 'draft', 'approve', 'cancel'):
        application.add_handler(CommandHandler(nom, commande, filters=prive))
    application.add_handler(MessageHandler(prive & filters.PHOTO, photographie))
    application.run_polling()


if __name__ == '__main__':
    main()
