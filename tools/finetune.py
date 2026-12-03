"""Fine-tune a multilingual Transformer reranker and measure it on held-out manuals."""
import argparse
import gzip
import json
import math
import random
import statistics
from pathlib import Path

from maintidoc import settings as cfg,storage
from tools.train import TEMPLATES

BASE="cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"

def run(output,epochs):
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification,AutoTokenizer

    torch.manual_seed(42)
    random.seed(42)
    storage.seed()
    rows={r["id"]:r for e in sorted(cfg.EQUIPMENT) for r in storage.fetch(e) if not r["doc"].startswith("import_")}
    with gzip.open(cfg.DATA/"adaptation.jsonl.gz","rt",encoding="utf8") as f:
        pairs=[json.loads(line) for line in f]
    from maintidoc.neural_rank import passage
    device="cuda" if torch.cuda.is_available() else "cpu"
    tokenizer=AutoTokenizer.from_pretrained(BASE)
    model=AutoModelForSequenceClassification.from_pretrained(BASE).to(device)
    if model.config.num_labels!=1:
        raise ValueError("Le checkpoint du reranker doit produire un logit par paire.")
    def logits(questions,passages):
        tokens=tokenizer(questions,passages,padding=True,truncation=True,max_length=256,return_tensors="pt").to(device)
        return model(**tokens).logits.reshape(-1)
    def evaluate():
        model.eval()
        ndcg=[];mrr=[]
        # Each query ranks all available passages of its equipment, including training manuals.
        with torch.no_grad():
            for e in sorted(cfg.EQUIPMENT):
                pool=[r for r in rows.values() if r["equipment"]==e]
                held=sorted({r["doc"] for r in pool})[3::4]
                for name in held:
                    code=name.split("_")[-1][:4]
                    for kind,templates in TEMPLATES.items():
                        gold=next(r["id"] for r in pool if r["doc"]==name and r["kind"]==kind and (kind!="texte" or r["page"]==1))
                        for template in templates:
                            q=template.format(c=code)
                            scores=[]
                            for i in range(0,len(pool),16):
                                batch=pool[i:i+16]
                                scores.extend(logits([q]*len(batch),[passage(r) for r in batch]).cpu().tolist())
                            order=sorted(range(len(pool)),key=lambda k:-scores[k])
                            pos=next(i+1 for i,k in enumerate(order) if pool[k]["id"]==gold)
                            mrr.append(1/pos if pos<=10 else 0)
                            ndcg.append(1/math.log2(pos+1) if pos<=5 else 0)
        return {"nDCG@5":statistics.mean(ndcg),"MRR@10":statistics.mean(mrr),"questions":len(mrr)}
    report={"base":BASE,"before":evaluate(),"epochs":epochs,"training_pairs":len(pairs)}
    optimizer=torch.optim.AdamW(model.parameters(),lr=2e-5)
    model.train()
    for epoch in range(epochs):
        for batch in DataLoader(pairs,batch_size=8,shuffle=True):
            values=logits(batch["question"],[passage(rows[key]) for key in batch["passage"]])
            loss=torch.nn.functional.binary_cross_entropy_with_logits(values,batch["label"].float().to(device))
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
            optimizer.step()
    report["after"]=evaluate()
    output.mkdir(parents=True,exist_ok=True)
    tokenizer.save_pretrained(output)
    model.save_pretrained(output)
    (output/"evaluation.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=cfg.STATE/"cross-encoder-v1")
    parser.add_argument("--epochs",type=int,default=1,choices=range(1,11))
    args=parser.parse_args()
    run(args.output,args.epochs)
