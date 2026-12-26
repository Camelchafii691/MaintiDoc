import streamlit as st
from client_api import appeler
from interface_tickets import afficher_tickets
from connexion_locale import jeton_local

st.set_page_config(page_title='MaintiDoc', page_icon='🔧')
st.title('MaintiDoc')
st.caption('Assistant documentaire · Références à vérifier dans le manuel · Aucun pilotage d’équipement')
try:
    jeton = jeton_local(st.get_option('server.address'))
except (ValueError, OSError, KeyError):
    st.error('La connexion locale est mal configurée. Relance avec lancer_web.py et ton fichier .env.')
    st.stop()
if jeton:
    st.sidebar.caption('Connexion locale automatique')
else:
    jeton = st.sidebar.text_input('Clé d’accès MaintiDoc', type='password')
if not jeton:
    st.info('Saisis ta clé d’accès pour consulter tes documents et équipements autorisés.')
    st.stop()
if st.session_state.get('identifiant_session') != jeton:
    for cle in ('resultat', 'brouillon_ticket', 'document_actif', 'documents'):
        st.session_state.pop(cle, None)
    st.session_state['identifiant_session'] = jeton
try:
    utilisateur = appeler('GET', '/me', jeton)
    st.sidebar.caption(f"Connecté : {utilisateur['id']}")
    if 'documents' not in st.session_state or st.sidebar.button('Actualiser les documents'):
        st.session_state['documents'] = appeler('GET', '/documents', jeton)['documents']
    with st.expander('Importer un PDF'):
        pdf = st.file_uploader('Choisir un document PDF', type=['pdf'])
        gauche, droite = st.columns(2)
        if gauche.button('Analyser le PDF', disabled=pdf is None):
            with st.spinner('Lecture du PDF…'):
                st.json(appeler('POST', '/documents/analyze', jeton,
                    files={'pdf': (pdf.name, pdf.getvalue(), 'application/pdf')}))
        if droite.button('Indexer le PDF', disabled=pdf is None):
            with st.spinner('Extraction et indexation…'):
                bilan = appeler('POST', '/documents', jeton,
                    files={'pdf': (pdf.name, pdf.getvalue(), 'application/pdf')})
                st.session_state['documents'] = appeler('GET', '/documents', jeton)['documents']
                st.session_state['document_actif'] = bilan['document']
                st.success(f"PDF indexé · {bilan['pages']} pages · {bilan['extraits']} extraits · {bilan['images']} images")
    documents = st.session_state['documents']
    if documents:
        actif = st.session_state.get('document_actif')
        document = st.selectbox('Document à consulter', documents,
            index=documents.index(actif) if actif in documents else 0)
        with st.form('recherche'):
            question = st.text_area('Ta question', max_chars=4000,
                placeholder='Consulte le manuel et l’historique de POMPE-01. Prépare un brouillon si nécessaire.')
            photo = st.file_uploader('Photo à comparer (facultatif)', type=['png', 'jpg', 'jpeg'])
            envoyer = st.form_submit_button('Rechercher', type='primary')
        if envoyer:
            st.session_state.pop('resultat', None)
            if not question.strip():
                st.warning('Écris une question.')
            else:
                with st.spinner('Consultation du document…'):
                    fichiers = {'photo': (photo.name, photo.getvalue(), photo.type)} if photo else None
                    r = appeler('POST', '/ask', jeton, data={'question': question, 'document': document}, files=fichiers)
                    st.session_state['resultat'] = r
                    if r.get('brouillon'):
                        st.session_state['brouillon_ticket'] = r['brouillon']
    else:
        st.info('Aucun document indexé autorisé. Importe un PDF déclaré par ton administrateur.')
    if 'resultat' in st.session_state:
        r = st.session_state['resultat']
        st.subheader('Réponse')
        st.markdown(r['reponse'])
        for c in r['citations']:
            with st.expander(f"{c['document']} · page {c['page']} · {c['type']}"):
                st.text(c['extrait'])
        for incertitude in r['incertitudes']:
            st.warning(incertitude)
        if r.get('clarification'):
            st.info(r['clarification'])
        st.caption('Outils utilisés · '+', '.join(r['outils']))
    afficher_tickets(jeton, utilisateur['equipment_ids'])
except Exception as erreur:
    st.error(str(erreur) if isinstance(erreur, ValueError) else 'Le backend est indisponible. Vérifie son démarrage.')
