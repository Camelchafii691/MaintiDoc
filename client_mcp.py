import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client

from autorisations import authentifier


async def appeler_outil(nom, jeton, **arguments):
    # Aucune identité fournie par le LLM : le jeton vient du backend authentifié.
    utilisateur = authentifier(jeton)
    permission = {"get_equipment_history": "history:read", "get_open_tickets": "tickets:read",
                  "create_ticket": "tickets:approve"}.get(nom)
    if not permission:
        raise ValueError("Outil MCP non autorisé.")
    utilisateur.autoriser(permission, equipement=arguments.get("equipment_id"))
    environnement = {k: os.environ[k] for k in (
        "PATH", "SYSTEMROOT", "MAINTIDOC_IDENTITIES_FILE", "MAINTIDOC_DATA_DIR",
    ) if k in os.environ}
    environnement["MAINTIDOC_MCP_TOKEN"] = jeton
    parametres = StdioServerParameters(command=sys.executable,
        args=[str(Path(__file__).with_name("serveur_mcp.py"))], env=environnement)
    async with asyncio.timeout(30):
        async with Client(stdio_client(parametres)) as client:
            resultat = await client.call_tool(nom, arguments)
    if resultat.is_error:
        raise ValueError("Le service MCP a refusé l’opération.")
    texte = "\n".join(x.text for x in resultat.content if hasattr(x, "text"))
    return json.loads(texte)


def consulter(nom, jeton, **arguments):
    return asyncio.run(appeler_outil(nom, jeton, **arguments))
