"""Approval receipts are short lived and bound to the exact immutable draft and actor."""
import hashlib
import hmac
import json
import os
import secrets
import time
import uuid
from .settings import allow
from .storage import connect

def view(user,equipment,table):
    allow(user,equipment)
    queries={"history":"SELECT date,observation FROM history WHERE equipment=? ORDER BY date DESC",
             "tickets":"SELECT id,title,description FROM tickets WHERE equipment=? ORDER BY rowid DESC"}
    with connect() as db:
        return [dict(r) for r in db.execute(queries[table],(equipment,))]

def draft(user,equipment,title,description):
    allow(user,equipment)
    if user!="technicien" or not title.strip() or not description.strip():
        raise PermissionError("Un technicien et un constat sont nécessaires.")
    row=dict(id=uuid.uuid4().hex,owner=user,equipment=equipment,title=title[:160],description=description[:2400],
             status="pending",expires=int(time.time())+900)
    with connect() as db:
        db.execute("INSERT INTO drafts VALUES(:id,:owner,:equipment,:title,:description,:status,:expires)",row)
    return row

def owned(db,user,ident):
    row=db.execute("SELECT * FROM drafts WHERE id=? AND owner=?",(ident,user)).fetchone()
    if not row:
        raise PermissionError("Brouillon inaccessible.")
    allow(user,row["equipment"])
    return dict(row)

def signature(row):
    key=os.environ["MAINTIDOC_SIGNING_KEY"].encode()
    data=json.dumps([row[k] for k in ("id","owner","equipment","title","description","expires")],ensure_ascii=False,separators=(",",":"))
    return hmac.new(key,data.encode(),hashlib.sha256).hexdigest()

def approve(user,ident):
    with connect() as db:
        row=owned(db,user,ident)
        if row["status"]=="cancelled" or time.time()>row["expires"]:
            raise ValueError("Le brouillon a expiré ou a été annulé.")
        return row,ident+"."+signature(row)

def create(user,equipment,title,description,token):
    allow(user,equipment)
    ident,_,mac=token.partition(".")
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=owned(db,user,ident)
        if ((equipment,title,description)!=(row["equipment"],row["title"],row["description"])
            or not hmac.compare_digest(signature(row),mac) or row["status"]=="cancelled" or time.time()>row["expires"]):
            raise PermissionError("Validation invalide pour ce contenu.")
        db.execute("INSERT OR IGNORE INTO tickets VALUES(?,?,?,?,?)",(ident,equipment,title,description,user))
        db.execute("UPDATE drafts SET status='created' WHERE id=?",(ident,))
        return {"id":ident,"statut":"créé"}

def cancel(user,ident):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row=owned(db,user,ident)
        if row["status"]=="created":
            raise ValueError("Ticket déjà créé.")
        db.execute("UPDATE drafts SET status='cancelled' WHERE id=?",(ident,))
        return {"statut":"annulé"}
