"""Rebuild the directly importable PGVector snapshot or query it from the CLI."""
import gzip
import json
import sys
from sklearn.feature_extraction.text import HashingVectorizer
from maintidoc import settings as cfg,storage

def vector(s):
    v=HashingVectorizer(n_features=128,alternate_sign=False,strip_accents="unicode").transform([s]).toarray()[0]
    return "["+",".join(f"{x:.6g}" for x in v)+"]"

def export():
    storage.seed()
    def lit(s):
        return "'"+s.replace("'","''")+"'"
    with gzip.open(cfg.ROOT/"db/10-demo.sql.gz","wt",encoding="utf8") as out:
        out.write("CREATE EXTENSION IF NOT EXISTS vector;\nCREATE TABLE IF NOT EXISTS demo_passages (id text PRIMARY KEY, equip text, doc text, page int, kind text, version text, passage text, embedding vector(128));\n")
        for equip in sorted(cfg.EQUIPMENT):
            for r in storage.fetch(equip):
                if r["doc"].startswith("import_"):
                    continue
                values=[r["id"],equip,r["doc"],str(r["page"]),r["kind"],r["version"],r["text"],vector(r["text"])]
                out.write("INSERT INTO demo_passages VALUES ("+",".join(map(lit,values))+") ON CONFLICT (id) DO NOTHING;\n")

if __name__=="__main__":
    if len(sys.argv)==1:
        export()
    else:
        from maintidoc.dense import pg
        eq,question=sys.argv[1:3]
        with pg() as db:
            for row in db.execute("SELECT doc,page,kind,passage FROM demo_passages WHERE equip=%s ORDER BY embedding <=> %s::vector LIMIT 3",(eq,vector(question))):
                print(*row,sep=" | ")
