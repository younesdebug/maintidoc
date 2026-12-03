"""Search, safe response composition and a read-only LangGraph workflow."""
import os
import re
from typing import TypedDict
from pydantic import BaseModel,Field
from . import settings as cfg,storage
from .retrieval import excerpt,match_panel,norm,rank,words,intent
from .mcp_client import call
from .tickets import draft

class Source(BaseModel):
    document:str
    page:int
    type:str
    version:str
    extrait:str

class Result(BaseModel):
    reponse:str
    sources:list[Source]=Field(default_factory=list)
    incertitude:bool=False
    historique:list[dict]=Field(default_factory=list)
    brouillon:dict|None=None

def uncertain():
    return Result(reponse="Je ne peux pas identifier une référence suffisamment précise. Indique le code affiché ou ajoute une image plus lisible.",incertitude=True)

def answer(user,equipment,q,image=None):
    cfg.allow(user,equipment)
    rows=storage.fetch(equipment)
    if not rows:
        return uncertain()
    if cfg.MODE=="dense":
        from . import dense
        text,vision=dense.search(q,equipment,image)
        if image:
            if not vision or vision[0][1]<.62 or (len(vision)>1 and vision[0][1]-vision[1][1]<.025):
                return uncertain()
            matched=next((r for r in rows if r["id"]==vision[0][0]),None)
            if not matched:
                return uncertain()
            rows=[r for r in rows if r["doc"]==matched["doc"]]
        fusion={}
        for group in (text,vision):
            for i,(key,sim) in enumerate(group):
                fusion[key]=fusion.get(key,0)+1/(60+i+1)
        pool=sorted((r for r in rows if r["id"] in fusion),key=lambda r:-fusion[r["id"]])[:12]
        if not pool:
            return uncertain()
        model_path=os.getenv("RERANKER_PATH")
        if model_path:
            from .neural_rank import rerank
            ordered=rerank(q,pool,model_path)
        else:
            ordered=rank(q,pool)
        chosen=dense.generate(q,ordered[:4])
    else:
        if image:
            matched=match_panel(image,rows)
            if not matched:
                return uncertain()
            rows=[r for r in rows if r["doc"]==matched["doc"]]
            q+=" "+matched["doc"].split("_")[-1].split(".")[0]
        codes=set(re.findall(r"\b[pv]\d{3}\b",norm(q)))
        if codes:
            rows=[r for r in rows if codes & (words(r["doc"])|words(r["text"]))]
        ordered=rank(q,rows)
        if not ordered:
            return uncertain()
        best=ordered[0]
        common=words(q)&words(best["text"])
        noise=words("signifie quelle quoi couleur montre panneau appareil pour photo référence joindre demander ticket historique explique question consulter voyant équipement")
        if not codes and not (common-noise):
            return uncertain()
        if not codes and not image and len(ordered)>1 and len({r["doc"] for r in ordered[:2]})>1:
            from .retrieval import score
            if abs(score(q,ordered[0])-score(q,ordered[1]))<0.15:
                return uncertain()
        chosen=[(best,excerpt(best))]
    if not chosen:
        return uncertain()
    sources=[Source(document=r["doc"],page=r["page"],type=r["kind"],version=r["version"],extrait=s) for r,s in chosen]
    return Result(reponse="\n".join(f"{s.extrait} [{i}]" for i,s in enumerate(sources,1)),sources=sources)

class State(TypedDict,total=False):
    user:str
    equipment:str
    question:str
    image:bytes|None
    history:bool
    ticket:bool
    response:Result

async def workflow(user,equipment,question,image=None,history=False,ticket=False):
    cfg.allow(user,equipment)
    state=State(user=user,equipment=equipment,question=question,image=image,
                history=history or "historique" in norm(question) or "interventions" in norm(question),
                ticket=ticket or "prepare un ticket" in norm(question))
    def retrieve(s):
        return {"response":answer(user,equipment,question,image)}
    async def consult(s):
        s["response"].historique=await call(user,"get_equipment_history",{"equipment_id":equipment})
        return {"response":s["response"]}
    def prepare(s):
        res=s["response"]
        if not res.incertitude:
            citation=res.sources[0]
            res.brouillon=draft(user,equipment,"Constat documentaire "+equipment,
                                f"{question}\n{citation.extrait}\nSource : {citation.document}, p. {citation.page}")
        return {"response":res}
    if cfg.MODE=="dense":
        from langchain_core.tools import StructuredTool
        from langgraph.graph import StateGraph,START,END
        tool=StructuredTool.from_function(func=lambda question: answer(user,equipment,question,image).model_dump(),name="recherche_documentaire",
            description="Recherche dans les pages autorisées de l’équipement sélectionné.")
        graph=StateGraph(State)
        graph.add_node("documents",lambda s:{"response":Result(**tool.invoke({"question":s["question"]}))})
        graph.add_node("historique",consult)
        graph.add_node("brouillon",prepare)
        graph.add_edge(START,"documents")
        graph.add_conditional_edges("documents",lambda s:"historique" if s["history"] else ("brouillon" if s["ticket"] else END))
        graph.add_conditional_edges("historique",lambda s:"brouillon" if s["ticket"] else END)
        graph.add_edge("brouillon",END)
        return (await graph.compile().ainvoke(state))["response"]
    state.update(retrieve(state))
    if state["history"]:
        state.update(await consult(state))
    if state["ticket"]:
        state.update(prepare(state))
    return state["response"]
