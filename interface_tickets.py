import streamlit as st
from client_api import appeler


def afficher_brouillon(jeton):
    b = st.session_state.get('brouillon_ticket')
    if not b:
        return
    st.subheader('Brouillon de ticket')
    st.write(f"Équipement : {b['equipment_id']}")
    st.write(f"Titre : {b['title']}")
    st.text(b['description'])
    st.caption(f"Brouillon {b['id']} · {b['status']}")
    if b['status'] not in ('en_attente_validation', 'approuve'):
        return
    accord = st.checkbox('J’approuve le contenu exact affiché ci-dessus.', key='accord_'+b['id'])
    gauche, droite = st.columns(2)
    if gauche.button('Approuver et créer', disabled=not accord):
        st.session_state['brouillon_ticket'] = appeler('POST', f"/drafts/{b['id']}/approve", jeton,
            json={'revision': b['revision'], 'confirmed': True})
        st.rerun()
    if droite.button('Annuler le brouillon'):
        st.session_state['brouillon_ticket'] = appeler('POST', f"/drafts/{b['id']}/cancel", jeton)
        st.rerun()


def afficher_tickets(jeton, equipements):
    with st.expander('Historique et tickets · service de démonstration'):
        if not equipements:
            st.info('Aucun équipement autorisé.')
        else:
            equipement = st.selectbox('Équipement', equipements)
            a, b = st.columns(2)
            if a.button('Consulter l’historique'):
                st.json(appeler('GET', f'/equipment/{equipement}/history', jeton))
            if b.button('Consulter les tickets ouverts'):
                st.json(appeler('GET', f'/equipment/{equipement}/tickets', jeton))
            with st.form('ticket'):
                titre = st.text_input('Titre du ticket', max_chars=160)
                description = st.text_area('Constat à transmettre', max_chars=6000)
                if st.form_submit_button('Préparer un brouillon'):
                    st.session_state['brouillon_ticket'] = appeler('POST', '/drafts', jeton,
                        json={'equipment_id': equipement, 'title': titre, 'description': description})
    afficher_brouillon(jeton)
