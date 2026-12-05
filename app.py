from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import streamlit as st

from agent import repondre_agent
from indexer_document import indexer_document
from lecture_document import lire_document
from recherche import DOCUMENT_DEMO

st.set_page_config(page_title="MaintiDoc")
st.title("MaintiDoc")

with st.expander("Importer un PDF"):
    pdf_charge = st.file_uploader("Choisir un document PDF", type=["pdf"])

    if st.button("Indexer le PDF", disabled=pdf_charge is None, type="primary"):
        try:
            with st.spinner("Extraction et indexation dans PGVector…"):
                with TemporaryDirectory() as dossier:
                    chemin = Path(dossier) / "document.pdf"
                    chemin.write_bytes(pdf_charge.getvalue())
                    document, pages, extraits, images = indexer_document(
                        chemin, pdf_charge.name
                    )

            st.session_state["document_actif"] = document
            st.session_state["nom_pdf_actif"] = pdf_charge.name
            st.session_state.pop("resultat", None)
            st.success(
                f"PDF indexé · {pages} pages · {extraits} extraits · {images} images"
            )
        except Exception as erreur:
            st.error(f"Impossible d’indexer ce PDF. {erreur}")

    if st.button("Analyser le PDF", disabled=pdf_charge is None):
        st.session_state.pop("apercu_pdf", None)

        try:
            with st.spinner("Lecture du PDF…"):
                with TemporaryDirectory() as dossier:
                    chemin = Path(dossier) / "document.pdf"
                    chemin.write_bytes(pdf_charge.getvalue())
                    pages, passages, images = lire_document(chemin)

            st.session_state["apercu_pdf"] = {
                "fichier": pdf_charge.name,
                "pages": pages,
                "tableaux": sum(p["type"] == "tableau" for p in passages),
                "images": len(images),
                "legendes": list(dict.fromkeys(
                    image["legende"] for image in images if image["legende"]
                )),
            }
        except Exception as erreur:
            st.error(f"Impossible de lire ce PDF. {erreur}")

    apercu = st.session_state.get("apercu_pdf")
    if apercu and pdf_charge is not None and apercu["fichier"] == pdf_charge.name:
        st.success(f"PDF analysé · {apercu['fichier']}")
        st.write(
            f"{apercu['pages']} pages · {apercu['tableaux']} tableaux détectés "
            f"· {apercu['images']} images"
        )
        for legende in apercu["legendes"]:
            st.write(legende)

document_actif = st.session_state.get("document_actif", DOCUMENT_DEMO)
nom_pdf_actif = st.session_state.get("nom_pdf_actif", "Attention Is All You Need")
st.caption(f"Document actif · {nom_pdf_actif}")

with st.form("recherche"):
    question = st.text_area(
        "Ta question",
        placeholder="Quel schéma montre le softmax ?",
    )
    photo = st.file_uploader(
        "Photo à comparer (facultatif)",
        type=["png", "jpg", "jpeg"],
    )
    envoyer = st.form_submit_button("Rechercher", type="primary")

if envoyer:
    st.session_state.pop("resultat", None)

    if not question.strip():
        st.warning("Écris une question pour lancer la recherche.")
    else:
        try:
            with st.spinner("MaintiDoc consulte le document…"):
                fichier = BytesIO(photo.getvalue()) if photo is not None else None
                st.session_state["resultat"] = repondre_agent(
                    question.strip(),
                    photo=fichier,
                    document=document_actif,
                )
        except Exception as erreur:
            st.error(f"La recherche a échoué. {erreur}")

if "resultat" in st.session_state:
    reponse, outils = st.session_state["resultat"]
    st.subheader("Réponse")
    st.markdown(reponse)
    if outils:
        st.caption("Outils utilisés · " + ", ".join(outils))
