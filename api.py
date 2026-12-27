"""Backend commun à Streamlit et Telegram, authentification et ACL côté serveur."""
import logging
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore, Lock
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from agent_maintenance import repondre
from autorisations import authentifier
from schemas import ApprovalInput, ReponseDocumentaire, TicketInput
from tickets_persistants import lire_brouillon
from workflow import demarrer, reprendre

log = logging.getLogger("maintidoc.audit")
bearer = HTTPBearer(auto_error=False)
app = FastAPI(title="MaintiDoc", version="0.4.0")
file_appels = defaultdict(deque)
verrou = Lock()
capacite = BoundedSemaphore(2)


class LimiterCorps:
    def __init__(self, app, maximum=34*1024*1024):
        self.app, self.maximum = app, maximum

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] not in ("POST", "PUT", "PATCH"):
            return await self.app(scope, receive, send)
        messages, total = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            total += len(message.get("body", b""))
            if total > self.maximum:
                return await JSONResponse({"detail": "Requête trop volumineuse."}, status_code=413)(scope, receive, send)
            messages.append(message)
            if not message.get("more_body", False):
                break
        async def relire():
            if messages:
                return messages.pop(0)
            return await receive()
        await self.app(scope, relire, send)


app.add_middleware(LimiterCorps)


def session(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    try:
        jeton = credentials.credentials if credentials else ""
        utilisateur = authentifier(jeton)
    except (PermissionError, OSError, KeyError, ValueError):
        raise HTTPException(401, "Authentification requise.", headers={"WWW-Authenticate": "Bearer"}) from None
    maintenant = time.monotonic()
    with verrou:
        q = file_appels[utilisateur.id]
        while q and q[0] < maintenant-60:
            q.popleft()
        if len(q) >= 30:
            raise HTTPException(429, "Limite de 30 requêtes par minute atteinte.")
        q.append(maintenant)
    return utilisateur, jeton


Session = Annotated[tuple, Depends(session)]


@contextmanager
def traitement():
    if not capacite.acquire(blocking=False):
        raise HTTPException(503, "Deux traitements sont déjà en cours. Réessaie plus tard.")
    try:
        yield
    finally:
        capacite.release()


@app.exception_handler(PermissionError)
async def permission_refusee(request, erreur):
    return JSONResponse({"detail": str(erreur)}, status_code=403)


@app.exception_handler(ValueError)
async def entree_invalide(request, erreur):
    return JSONResponse({"detail": str(erreur)}, status_code=400)


@app.exception_handler(Exception)
async def service_indisponible(request, erreur):
    log.error("service_error path=%s type=%s", request.url.path, type(erreur).__name__)
    return JSONResponse({"detail": "Service indisponible. Consulte les journaux du backend."}, status_code=503)


@app.middleware("http")
async def mesurer(request: Request, call_next):
    debut = time.monotonic()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    log.info("request method=%s path=%s status=%s latency_ms=%.0f", request.method,
             request.url.path, response.status_code, (time.monotonic()-debut)*1000)
    return response


@app.get("/health")
def sante():
    return {"status": "ok", "version": "0.4.0", "maintenance": "simulation"}


@app.get("/me")
def moi(s: Session):
    u, _ = s
    return {"id": u.id, "documents": u.documents, "equipment_ids": u.equipements, "permissions": u.permissions}


@app.get("/documents")
def documents(s: Session):
    import psycopg
    from configuration import url_postgres, stockage
    u, _ = s
    u.autoriser("documents:read")
    if stockage() == "qdrant":
        from stockage_qdrant import lister_documents
        return {"documents": lister_documents(u.documents)}
    with psycopg.connect(url_postgres(), connect_timeout=10) as base:
        lignes = base.execute("SELECT DISTINCT document FROM passages WHERE document=ANY(%s) ORDER BY document", (list(u.documents),)).fetchall()
    return {"documents": [x[0] for x in lignes]}


@app.post("/documents/analyze")
def analyser_document(s: Session, pdf: UploadFile = File()):
    from lecture_document import lire_document
    u, _ = s
    u.autoriser("documents:upload")
    donnees = pdf.file.read(32*1024*1024+1)
    verifier_pdf(donnees)
    with traitement(), TemporaryDirectory() as dossier:
        p = Path(dossier)/"document.pdf"
        p.write_bytes(donnees)
        pages, passages, images = lire_document(p)
    tableaux = {(p["page"], p.get("tableau", 0)) for p in passages if p["type"] == "tableau"}
    return {"pages": pages, "tableaux": len(tableaux), "images": len(images)}


def verifier_pdf(donnees):
    import pymupdf
    if len(donnees) > 32*1024*1024 or not donnees.startswith(b"%PDF-"):
        raise ValueError("PDF attendu, taille maximale 32 Mo.")
    try:
        with pymupdf.open(stream=donnees, filetype="pdf") as pdf:
            if pdf.needs_pass or not 1 <= len(pdf) <= 200:
                raise ValueError("PDF non chiffré de 1 à 200 pages attendu.")
    except pymupdf.FileDataError as erreur:
        raise ValueError("PDF invalide.") from erreur


@app.post("/documents")
def importer(s: Session, pdf: UploadFile = File()):
    import hashlib
    from indexer_document import indexer_document
    u, _ = s
    u.autoriser("documents:upload")
    donnees = pdf.file.read(32*1024*1024+1)
    verifier_pdf(donnees)
    nom = Path((pdf.filename or "document.pdf").replace("\\", "/")).name
    document = f"{Path(nom).stem}-{hashlib.sha256(donnees).hexdigest()[:12]}.pdf"
    # Le contenu doit être autorisé par un administrateur avant l'indexation.
    u.autoriser("documents:read", document=document)
    with traitement(), TemporaryDirectory() as dossier:
        chemin = Path(dossier)/"document.pdf"
        chemin.write_bytes(donnees)
        doc, pages, extraits, images = indexer_document(chemin, nom)
    return {"document": doc, "pages": pages, "extraits": extraits, "images": images}


@app.post("/ask", response_model=ReponseDocumentaire)
def demander(s: Session, question: str = Form(min_length=1, max_length=4000),
             document: str = Form(min_length=1, max_length=300), photo: UploadFile | None = File(default=None)):
    from vision import MAX_PHOTO, valider_photo
    u, jeton = s
    u.autoriser("documents:read", document=document)
    donnees = valider_photo(photo.file.read(MAX_PHOTO+1)) if photo else None
    with traitement():
        return repondre(question, document, jeton, photo=donnees)


@app.get("/equipment/{equipment_id}/history")
def historique(equipment_id: str, s: Session):
    from client_mcp import consulter
    return consulter("get_equipment_history", s[1], equipment_id=equipment_id)


@app.get("/equipment/{equipment_id}/tickets")
def tickets(equipment_id: str, s: Session):
    from client_mcp import consulter
    return consulter("get_open_tickets", s[1], equipment_id=equipment_id)


@app.post("/drafts", status_code=201)
def preparer(contenu: TicketInput, s: Session):
    return demarrer(s[1], contenu.model_dump())


@app.get("/drafts/{draft_id}")
def brouillon(draft_id: str, s: Session):
    return lire_brouillon(s[0], draft_id)


@app.post("/drafts/{draft_id}/approve")
def valider(draft_id: str, contenu: ApprovalInput, s: Session):
    return reprendre(s[1], draft_id, contenu.revision, confirmer=True)


@app.post("/drafts/{draft_id}/cancel")
def abandonner(draft_id: str, s: Session):
    return reprendre(s[1], draft_id, confirmer=False)
