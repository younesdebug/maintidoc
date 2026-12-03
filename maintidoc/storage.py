import json
import sqlite3
from contextlib import contextmanager
from . import settings as cfg
from .documents import extract

@contextmanager
def connect():
    db=sqlite3.connect(cfg.DB,timeout=30)
    db.row_factory=sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()

def init():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY,doc TEXT,version TEXT,equipment TEXT,page INTEGER,kind TEXT,text TEXT,image BLOB);
        CREATE INDEX IF NOT EXISTS chunks_equipment ON chunks(equipment);
        CREATE TABLE IF NOT EXISTS drafts(id TEXT PRIMARY KEY,owner TEXT,equipment TEXT,title TEXT,description TEXT,status TEXT,expires INTEGER);
        CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY REFERENCES drafts(id),equipment TEXT,title TEXT,description TEXT,owner TEXT);
        CREATE TABLE IF NOT EXISTS history(equipment TEXT,date TEXT,observation TEXT, PRIMARY KEY(equipment,date));
        """)
        db.executemany("INSERT OR IGNORE INTO history VALUES(?,?,?)",[
            ("P-01","2026-10-14","P101 observé. Relevé du compteur archivé, dossier de formation H-14."),
            ("P-01","2026-11-03","Fiche de tournée revue, dossier H-21."),
            ("V-01","2026-11-08","Contrôle visuel consigné dans H-25.")])

def save(rows):
    with connect() as db:
        db.execute("DELETE FROM chunks WHERE doc=? AND equipment=?",(rows[0]["doc"],rows[0]["equipment"]))
        db.executemany("INSERT INTO chunks VALUES(:id,:doc,:version,:equipment,:page,:kind,:text,:image)",rows)

def seed():
    init()
    with connect() as db:
        existing={(r[0],r[1]) for r in db.execute("SELECT DISTINCT equipment,doc FROM chunks")}
    for item in json.loads((cfg.DATA/"manifest.json").read_text(encoding="utf8")):
        if (item["equipment"],item["name"]) not in existing:
            save(extract((cfg.DATA/"manuals"/item["name"]).read_bytes(),item["name"],item["equipment"]))

def fetch(equipment):
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM chunks WHERE equipment=? ORDER BY id",(equipment,))]
