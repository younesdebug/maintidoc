import asyncio
import base64
import binascii
import io
import secrets
import time
from collections import defaultdict,deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI,Depends,File,Form,HTTPException,UploadFile
from fastapi.responses import FileResponse,JSONResponse
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from PIL import Image
from pydantic import BaseModel,Field
from . import storage,settings as cfg,tickets
from .access import setup
from .mcp_client import call
from .service import workflow,Result

@asynccontextmanager
async def lifespan(app):
    app.state.accounts=setup()
    storage.seed()
    yield

app=FastAPI(title="MaintiDoc",version="1.0",lifespan=lifespan)
bearer=HTTPBearer()
counters=defaultdict(deque)

def identity(credentials: Annotated[HTTPAuthorizationCredentials,Depends(bearer)]):
    for user in cfg.ACCESS:
        if secrets.compare_digest(credentials.credentials,app.state.accounts[user]):
            now=time.monotonic()
            q=counters[user]
            while q and q[0]<now-60:
                q.popleft()
            if len(q)>=90:
                raise HTTPException(429,"Limite de requêtes atteinte.")
            q.append(now)
            return user
    raise HTTPException(401,"Clé invalide.")

Actor=Annotated[str,Depends(identity)]

@app.exception_handler(PermissionError)
async def denied(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=403)

@app.exception_handler(ValueError)
async def invalid(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=422)

class Question(BaseModel):
    equipment:str
    question:str=Field(min_length=1,max_length=1500)
    image:str|None=Field(default=None,max_length=5_600_000)
    historique:bool=False
    ticket:bool=False

@app.get("/")
def home():
    return FileResponse(cfg.ROOT/"web.html")

@app.get("/profil")
def profil(user:Actor):
    return {"identite":user,"equipements":sorted(cfg.ACCESS[user]),"mode":cfg.MODE}

@app.post("/question",response_model=Result)
async def ask(body:Question,user:Actor):
    cfg.allow(user,body.equipment)
    blob=None
    if body.image:
        try:
            blob=base64.b64decode(body.image,validate=True)
            with Image.open(io.BytesIO(blob)) as im:
                if im.format not in ("PNG","JPEG","WEBP") or im.width*im.height>16_000_000:
                    raise ValueError("Image trop grande ou type non pris en charge.")
                im.verify()
        except (OSError,binascii.Error,Image.DecompressionBombError) as e:
            raise ValueError("Image illisible.") from e
    return await workflow(user,body.equipment,body.question,blob,body.historique,body.ticket)

@app.get("/historique/{equipment}")
async def history(equipment:str,user:Actor):
    cfg.allow(user,equipment)
    return await call(user,"get_equipment_history",{"equipment_id":equipment})

@app.get("/tickets/{equipment}")
async def opened(equipment:str,user:Actor):
    cfg.allow(user,equipment)
    return await call(user,"get_open_tickets",{"equipment_id":equipment})

@app.post("/brouillons/{ident}/approuver")
async def approve(ident:str,user:Actor):
    row,token=tickets.approve(user,ident)
    return await call(user,"create_ticket",dict(equipment_id=row["equipment"],title=row["title"],
                                                description=row["description"],approval_token=token))

@app.post("/brouillons/{ident}/annuler")
def cancel(ident:str,user:Actor):
    return tickets.cancel(user,ident)

@app.get("/documents/{equipment}/{name}")
def document(equipment:str,name:str,user:Actor):
    cfg.allow(user,equipment)
    if Path(name).name!=name or not name.endswith(".pdf"):
        raise HTTPException(404)
    with storage.connect() as db:
        if not db.execute("SELECT 1 FROM chunks WHERE equipment=? AND doc=?",(equipment,name)).fetchone():
            raise HTTPException(404)
    path=cfg.STATE/"uploads"/equipment/name
    if not path.exists():
        path=cfg.DATA/"manuals"/name
    return FileResponse(path,media_type="application/pdf",filename=name)

@app.post("/documents")
async def upload(user:Actor,equipment:Annotated[str,Form()],file:Annotated[UploadFile,File()]):
    import hashlib
    from .documents import extract
    cfg.allow(user,equipment)
    if user!="technicien":
        raise PermissionError("Import réservé au technicien.")
    blob=await file.read(12_000_001)
    if len(blob)>12_000_000 or not blob.startswith(b"%PDF-"):
        raise ValueError("PDF attendu, maximum 12 Mo.")
    name="import_"+hashlib.sha256(blob).hexdigest()[:20]+".pdf"
    path=cfg.STATE/"uploads"/equipment/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(blob)
    if cfg.MODE=="dense":
        from .dense import index_pdf
        count=await asyncio.to_thread(index_pdf,blob,name,equipment)
    else:
        rows=await asyncio.to_thread(extract,blob,name,equipment)
        storage.save(rows)
        count=len(rows)
    return {"document":name,"passages":count}
