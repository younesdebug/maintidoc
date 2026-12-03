import io
import json
import math
import re
import unicodedata
from functools import lru_cache

import numpy as np
from .documents import thumbnail
from .settings import DATA

def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c))

STOP=set("de du le la les des un une et pour sur au que quel quelle je il ce en dans me the of is what for to a of".split())

@lru_cache(maxsize=12000)
def words(text):
    return frozenset(re.findall(r"[a-z0-9]+",norm(text)))-STOP

def intent(q):
    s=norm(q)
    if any(x in s for x in ("joindre","piece","champ","tableau","justificatif","enregistrer","attach","record","destinataire")):
        return "tableau"
    if any(x in s for x in ("schema","figure","illustration","dessin","panel","image de reference")):
        return "figure"
    return "texte"

def features(q,row):
    qw=words(q)
    body=words(row["text"])
    hit=qw & body
    code=set(re.findall(r"\b[pv]\d{3}\b",norm(q)))
    return [len(hit)/max(1,len(qw)),len(hit)/math.sqrt(max(1,len(body)*len(qw))),
            float(bool(code & words(row["doc"]))),float(intent(q)==row["kind"]),
            float(row["kind"]=="texte" and row["page"]==1),
            float(bool(code & body)),float(any(len(w)>4 for w in hit))]

@lru_cache(maxsize=1)
def weights():
    return json.loads((DATA/"reranker.json").read_text(encoding="utf8"))

def score(q,row,variant="adapte"):
    x=features(q,row)
    if variant=="lexical":
        return x[1]
    if variant=="initial":
        return x[0]+0.35*x[3]+0.2*x[2]
    w=weights()
    return sum(a*b for a,b in zip(x,w["coef"]))+w["intercept"]

def rank(q,rows,variant="adapte"):
    return sorted(rows,key=lambda r:score(q,r,variant),reverse=True)

def match_panel(blob,rows):
    query=thumbnail(blob)
    distances=sorted((float(np.mean(np.abs(query-thumbnail(r["image"])))),r["id"],r)
                     for r in rows if r["image"])
    if not distances or distances[0][0]>.065 or (len(distances)>1 and distances[1][0]-distances[0][0]<.003):
        return None
    return distances[0][2]

def excerpt(row):
    s=row["text"]
    if row["kind"]=="texte":
        m=re.search(r"(Sur [PV]-\d+, le signal .+?La couleur de référence est [^.]+\.)",s)
        if m:
            return m.group(1)
    return s[:900]
