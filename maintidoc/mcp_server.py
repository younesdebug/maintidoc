import os
from mcp.server.fastmcp import FastMCP
from . import tickets
from .storage import init
mcp=FastMCP("Atelier MaintiDoc")
# The trusted API starts this private stdio server with the authenticated identity.
USER=os.environ.get("MAINTIDOC_ACTOR","")

@mcp.tool()
def get_equipment_history(equipment_id:str)->list[dict]:
    """Historique autorisé de l'équipement."""
    return tickets.view(USER,equipment_id,"history")

@mcp.tool()
def get_open_tickets(equipment_id:str)->list[dict]:
    """Tickets ouverts visibles pour cet équipement."""
    return tickets.view(USER,equipment_id,"tickets")

@mcp.tool()
def create_ticket(equipment_id:str,title:str,description:str,approval_token:str)->dict:
    """Crée le ticket exact après vérification du reçu signé d'approbation."""
    return tickets.create(USER,equipment_id,title,description,approval_token)

if __name__=="__main__":
    init()
    mcp.run(transport="stdio")
