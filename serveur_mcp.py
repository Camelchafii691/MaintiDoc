"""Serveur MCP stdio local. L'identité est fixée par le processus appelant."""
import os

from mcp.server import MCPServer

from autorisations import authentifier
from tickets_persistants import creer_ticket_approuve, historique, tickets_ouverts

serveur = MCPServer("MaintiDoc Maintenance")


def identite():
    return authentifier(os.getenv("MAINTIDOC_MCP_TOKEN", ""))


@serveur.tool()
def get_equipment_history(equipment_id: str) -> dict:
    """Historique de démonstration accessible à l'utilisateur authentifié."""
    return historique(identite(), equipment_id)


@serveur.tool()
def get_open_tickets(equipment_id: str) -> dict:
    """Tickets ouverts accessibles à l'utilisateur authentifié."""
    return tickets_ouverts(identite(), equipment_id)


@serveur.tool()
def create_ticket(equipment_id: str, title: str, description: str, approval_token: str) -> dict:
    """Crée un ticket uniquement avec une approbation serveur valide du contenu exact."""
    return creer_ticket_approuve(identite(), equipment_id, title, description, approval_token)


if __name__ == "__main__":
    serveur.run(transport="stdio")
