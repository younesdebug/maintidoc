"""Train a small, explainable bilingual learning-to-rank model on labelled pairs."""
import json
import gzip
import math
import random
import statistics
import time
from pathlib import Path
from sklearn.linear_model import LogisticRegression
from maintidoc import storage
from maintidoc.settings import DATA,ROOT
from maintidoc.retrieval import features,rank,weights

TEMPLATES={
    "texte":["Que signifie {c} ?", "Explique le signal {c} sur cet appareil.", "What does {c} mean?",
             "À quoi correspond le code {c} ?", "Quelle est la signification de {c} ?","Interprète {c}."],
    "tableau":["Quelle pièce joindre pour {c} ?", "Quel champ enregistrer pour {c} ?","What should I attach for {c}?",
               "Trouve le justificatif pour {c}.","Who is the destinataire for {c}?","Consulte le tableau de {c}."],
    "figure":["Montre le schéma de {c}.","Quelle figure illustre {c} ?","Show the panel for {c}.",
              "Je cherche le dessin de {c}.","Retrouve l’illustration de {c}.","Affiche l’image de référence de {c}."],
}

def main():
    storage.seed()
    rng=random.Random(504)
    samples=[]
    evals=[]
    lookup={}
    for equip in ("P-01","V-01"):
        rows=storage.fetch(equip)
        lookup.update({r["id"]:r for r in rows})
        names=sorted({r["doc"] for r in rows})
        for j,name in enumerate(names):
            code=name.split("_")[1][:4]
            for kind,templates in TEMPLATES.items():
                pos=next(r for r in rows if r["doc"]==name and r["kind"]==kind and (kind!="texte" or r["page"]==1))
                for t in templates:
                    q=t.format(c=code)
                    if j%4==3:
                        evals.append((q,equip,pos["id"]))
                    else:
                        near=[r for r in rows if r["doc"]==name and r["id"]!=pos["id"]]
                        far=[r for r in rows if r["doc"]!=name and names.index(r["doc"])%4!=3 and r["kind"]==kind]
                        for r,label in [(pos,1),(rng.choice(near),0),(rng.choice(far),0)]:
                            samples.append(dict(question=q,passage=r["id"],label=label,doc=r["doc"],page=r["page"],kind=r["kind"]))
    X=[features(s["question"],lookup[s["passage"]]) for s in samples]
    clf=LogisticRegression(C=1.0,random_state=5).fit(X,[s["label"] for s in samples])
    model={"version":1,"coef":clf.coef_[0].tolist(),"intercept":float(clf.intercept_[0])}
    (DATA/"reranker.json").write_text(json.dumps(model,indent=2))
    weights.cache_clear()
    with gzip.open(DATA/"adaptation.jsonl.gz","wt",encoding="utf8") as out:
        for sample in samples:
            out.write(json.dumps(sample,ensure_ascii=False)+"\n")
    report={"train_pairs":len(samples),"test_queries":len(evals),"split":"24 fiches apprentissage / 8 fiches test, par code cible. Gabarits partagés.","results":{}}
    sets={e:storage.fetch(e) for e in ("P-01","V-01")}
    for variant in ("lexical","initial","adapte"):
        rr=[]; dcg=[];elapsed=[]
        for q,e,gold in evals:
            t=time.perf_counter()
            results=rank(q,sets[e],variant)
            elapsed.append(1000*(time.perf_counter()-t))
            n=[r["id"] for r in results].index(gold)+1
            rr.append(1/n if n<=10 else 0)
            dcg.append(1/math.log2(1+n) if n<=5 else 0)
        report["results"][variant]={"nDCG@5":round(statistics.mean(dcg),4),"MRR@10":round(statistics.mean(rr),4),"ms_mediane":round(statistics.median(elapsed),2)}
    (ROOT/"docs/evaluation.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    print(report)

if __name__=="__main__":
    main()
