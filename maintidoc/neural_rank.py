from functools import lru_cache

def passage(row):
    return f"{row['doc']} | page {row['page']} | {row['kind']} | {row['text']}"

@lru_cache(maxsize=1)
def load(path):
    from transformers import AutoModelForSequenceClassification,AutoTokenizer
    import torch
    device="cuda" if torch.cuda.is_available() else "cpu"
    return (AutoTokenizer.from_pretrained(path,local_files_only=True),
            AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True).to(device).eval(),device)

def rerank(question,rows,path):
    import torch
    tokenizer,model,device=load(path)
    tokens=tokenizer([question]*len(rows),[passage(r) for r in rows],padding=True,truncation=True,
                     max_length=256,return_tensors="pt").to(device)
    with torch.inference_mode():
        scores=model(**tokens).logits.reshape(-1).tolist()
    return [r for score,r in sorted(zip(scores,rows),key=lambda item:-item[0])]
