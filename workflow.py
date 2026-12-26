"""Brouillon durable -> interruption humaine -> création MCP idempotente."""
from threading import RLock
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from autorisations import authentifier
from client_mcp import consulter
from configuration import chemin_donnees
from tickets_persistants import annuler, approuver, creer_brouillon, lire_brouillon

VERROU = RLock()


class EtatTicket(TypedDict, total=False):
    draft_id: str
    owner: str
    historique: dict
    tickets: dict
    decision: bool
    resultat: dict


def construire_graphe(jeton, checkpointer):
    utilisateur = authentifier(jeton)

    def consulter_sources(etat):
        b = lire_brouillon(utilisateur, etat["draft_id"])
        return {
            "historique": consulter("get_equipment_history", jeton, equipment_id=b["equipment_id"]),
            "tickets": consulter("get_open_tickets", jeton, equipment_id=b["equipment_id"]),
        }

    def validation(etat):
        b = lire_brouillon(utilisateur, etat["draft_id"])
        choix = interrupt({"brouillon": b, "historique": etat["historique"],
                           "tickets": etat["tickets"], "action": "approbation_humaine_requise"})
        # Une reprise seule n'est pas une approbation : le nœud suivant la vérifie en base.
        return {"decision": choix is True}

    def creer(etat):
        b = lire_brouillon(utilisateur, etat["draft_id"])
        if b["status"] not in ("approuve", "cree", "ticket_existant"):
            raise PermissionError("Approbation humaine requise.")
        # Relire le jeton stocké, jamais une chaîne produite par le modèle.
        from tickets_persistants import ouvrir_base
        with ouvrir_base() as base:
            jeton_approbation = base.execute("SELECT approval_token FROM drafts WHERE id=? AND owner=?",
                                           (b["id"], utilisateur.id)).fetchone()[0]
        resultat = consulter("create_ticket", jeton, equipment_id=b["equipment_id"],
                             title=b["title"], description=b["description"],
                             approval_token=jeton_approbation)
        return {"resultat": resultat}

    def abandonner(etat):
        return {"resultat": annuler(utilisateur, etat["draft_id"])}

    graphe = StateGraph(EtatTicket)
    graphe.add_node("consulter", consulter_sources)
    graphe.add_node("validation", validation)
    graphe.add_node("creer", creer)
    graphe.add_node("annuler", abandonner)
    graphe.add_edge(START, "consulter")
    graphe.add_edge("consulter", "validation")
    graphe.add_conditional_edges("validation", lambda e: "creer" if e["decision"] else "annuler")
    graphe.add_edge("creer", END)
    graphe.add_edge("annuler", END)
    return graphe.compile(checkpointer=checkpointer)


def demarrer(jeton, contenu):
    utilisateur = authentifier(jeton)
    # Les permissions de consultation sont nécessaires avant toute sauvegarde.
    for p in ("history:read", "tickets:read"):
        utilisateur.autoriser(p, equipement=contenu["equipment_id"])
    b = creer_brouillon(utilisateur, contenu)
    with VERROU, SqliteSaver.from_conn_string(str(chemin_donnees("workflow.sqlite3"))) as saver:
        graphe = construire_graphe(jeton, saver)
        resultat = graphe.invoke({"draft_id": b["id"], "owner": utilisateur.id},
                                 {"configurable": {"thread_id": b["id"]}})
    return {**b, "historique": resultat["historique"], "tickets": resultat["tickets"]}


def reprendre(jeton, draft_id, revision=None, *, confirmer=False):
    utilisateur = authentifier(jeton)
    with VERROU, SqliteSaver.from_conn_string(str(chemin_donnees("workflow.sqlite3"))) as saver:
        b = lire_brouillon(utilisateur, draft_id)
        if confirmer:
            approuver(utilisateur, draft_id, revision)
        else:
            annuler(utilisateur, draft_id)
        graphe = construire_graphe(jeton, saver)
        config = {"configurable": {"thread_id": draft_id}}
        instantane = graphe.get_state(config)
        if instantane.next:
            commande = Command(resume=confirmer) if instantane.interrupts else None
            graphe.invoke(commande, config)
    return lire_brouillon(utilisateur, draft_id)
