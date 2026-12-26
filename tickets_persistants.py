"""Service de démonstration : approbations liées au contenu et à l'identité."""
import json
import secrets
import sqlite3
from contextlib import contextmanager
from time import time
from uuid import uuid4

from configuration import chemin_donnees
from schemas import TicketInput

HISTORIQUE = {
    "POMPE-01": [
        {"reference": "INT-002", "date": "2026-11-18", "action": "Remplacement du joint d’étanchéité."},
        {"reference": "INT-001", "date": "2026-10-12", "action": "Inspection préventive de la pompe."},
    ],
    "COMPRESSEUR-01": [
        {"reference": "INT-003", "date": "2026-11-21", "action": "Contrôle du filtre à air."},
    ],
}


@contextmanager
def ouvrir_base():
    base = sqlite3.connect(chemin_donnees("maintenance-v2.sqlite3"), timeout=20)
    base.row_factory = sqlite3.Row
    base.executescript("""
        CREATE TABLE IF NOT EXISTS drafts (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL, revision TEXT NOT NULL,
            equipment_id TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL,
            status TEXT NOT NULL, expires REAL NOT NULL,
            approval_token TEXT UNIQUE, approved_by TEXT, ticket_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, equipment_id TEXT NOT NULL,
            title TEXT NOT NULL, title_key TEXT NOT NULL, description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ouvert', draft_id TEXT UNIQUE NOT NULL,
            approved_by TEXT NOT NULL,
            UNIQUE(equipment_id, title_key)
        );
        CREATE TABLE IF NOT EXISTS audit (
            at REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL
        );
    """)
    try:
        with base:
            yield base
    finally:
        base.close()


def verifier_equipement(identite, permission, equipment_id):
    identite.autoriser(permission, equipement=equipment_id)
    if equipment_id not in HISTORIQUE:
        raise ValueError("Équipement inconnu dans le service de démonstration.")


def historique(identite, equipment_id):
    verifier_equipement(identite, "history:read", equipment_id)
    return {"simulation": True, "equipment_id": equipment_id, "interventions": HISTORIQUE[equipment_id]}


def tickets_ouverts(identite, equipment_id):
    verifier_equipement(identite, "tickets:read", equipment_id)
    with ouvrir_base() as base:
        lignes = base.execute(
            "SELECT id, title, status FROM tickets WHERE equipment_id=? AND status='ouvert' ORDER BY id DESC",
            (equipment_id,),
        ).fetchall()
    return {"simulation": True, "equipment_id": equipment_id, "tickets": [dict(x) for x in lignes]}


def creer_brouillon(identite, contenu):
    contenu = TicketInput.model_validate(contenu)
    verifier_equipement(identite, "tickets:prepare", contenu.equipment_id)
    identifiant, revision = uuid4().hex, uuid4().hex
    with ouvrir_base() as base:
        base.execute("INSERT INTO drafts (id,owner,revision,equipment_id,title,description,status,expires) VALUES (?,?,?,?,?,?,?,?)",
                     (identifiant, identite.id, revision, contenu.equipment_id, contenu.title,
                      contenu.description, "en_attente_validation", time()+3600))
        base.execute("INSERT INTO audit VALUES (?,?,?,?)", (time(), identite.id, "draft.prepare", identifiant))
    return lire_brouillon(identite, identifiant)


def _brouillon(base, identite, identifiant):
    ligne = base.execute("SELECT * FROM drafts WHERE id=? AND owner=?", (identifiant, identite.id)).fetchone()
    if not ligne:
        raise PermissionError("Brouillon inaccessible.")
    identite.autoriser("tickets:prepare", equipement=ligne["equipment_id"])
    return dict(ligne)


def lire_brouillon(identite, identifiant):
    with ouvrir_base() as base:
        resultat = _brouillon(base, identite, identifiant)
    resultat.pop("approval_token", None)
    return resultat


def approuver(identite, identifiant, revision):
    with ouvrir_base() as base:
        base.execute("BEGIN IMMEDIATE")
        b = _brouillon(base, identite, identifiant)
        verifier_equipement(identite, "tickets:approve", b["equipment_id"])
        if b["revision"] != revision:
            raise ValueError("Le contenu a changé : relis le brouillon.")
        if b["status"] not in ("en_attente_validation", "approuve", "cree", "ticket_existant"):
            raise ValueError("Ce brouillon ne peut plus être approuvé.")
        if b["expires"] < time() and b["status"] not in ("cree", "ticket_existant"):
            raise ValueError("Brouillon expiré : prépare un nouveau brouillon.")
        jeton = b["approval_token"] or secrets.token_urlsafe(32)
        if b["status"] not in ("cree", "ticket_existant"):
            base.execute("UPDATE drafts SET status='approuve', approval_token=?, approved_by=? WHERE id=?",
                         (jeton, identite.id, identifiant))
            base.execute("INSERT INTO audit VALUES (?,?,?,?)", (time(), identite.id, "draft.approve", identifiant))
        return jeton


def annuler(identite, identifiant):
    with ouvrir_base() as base:
        base.execute("BEGIN IMMEDIATE")
        b = _brouillon(base, identite, identifiant)
        if b["status"] in ("cree", "ticket_existant"):
            raise ValueError("Le ticket est déjà traité.")
        base.execute("UPDATE drafts SET status='annule', approval_token=NULL WHERE id=?", (identifiant,))
        base.execute("INSERT INTO audit VALUES (?,?,?,?)", (time(), identite.id, "draft.cancel", identifiant))
    return lire_brouillon(identite, identifiant)


def creer_ticket_approuve(identite, equipment_id, title, description, approval_token):
    verifier_equipement(identite, "tickets:approve", equipment_id)
    contenu = TicketInput(equipment_id=equipment_id, title=title, description=description)
    with ouvrir_base() as base:
        base.execute("BEGIN IMMEDIATE")
        ligne = base.execute("SELECT * FROM drafts WHERE approval_token=? AND owner=?",
                             (approval_token, identite.id)).fetchone()
        if not ligne:
            raise PermissionError("Approbation absente ou inaccessible.")
        b = dict(ligne)
        if any(b[k] != v for k, v in contenu.model_dump().items()) or b["approved_by"] != identite.id:
            raise PermissionError("L’approbation ne correspond pas au contenu ou à l’utilisateur.")
        if b["status"] in ("cree", "ticket_existant"):
            return {"status": b["status"], "reference": f"MNT-{b['ticket_id']:04d}"}
        if b["status"] != "approuve" or b["expires"] < time():
            raise PermissionError("Approbation annulée ou expirée.")
        cle = " ".join(title.casefold().split())
        existant = base.execute("SELECT id FROM tickets WHERE equipment_id=? AND title_key=?",
                               (equipment_id, cle)).fetchone()
        if existant:
            numero, statut = existant["id"], "ticket_existant"
        else:
            numero = base.execute("INSERT INTO tickets (equipment_id,title,title_key,description,draft_id,approved_by) VALUES (?,?,?,?,?,?)",
                                  (equipment_id, title, cle, description, b["id"], identite.id)).lastrowid
            statut = "cree"
        base.execute("UPDATE drafts SET status=?, ticket_id=? WHERE id=?", (statut, numero, b["id"]))
        base.execute("INSERT INTO audit VALUES (?,?,?,?)", (time(), identite.id, "ticket."+statut, b["id"]))
        return {"status": statut, "reference": f"MNT-{numero:04d}"}
