import base64
import os
import httpx
import streamlit as st
st.set_page_config(page_title="MaintiDoc",page_icon="📘")
st.title("MaintiDoc")
api=os.getenv("API_URL","http://127.0.0.1:8000")
token=st.sidebar.text_input("Clé d’accès locale",type="password")
if not token:
    st.info("Entre ta clé de technicien ou de visiteur dans la barre latérale.")
    st.stop()
headers={"Authorization":"Bearer "+token}
def req(method,path,**kwargs):
    try:
        r=httpx.request(method,api+path,headers=headers,timeout=300,**kwargs)
        r.raise_for_status()
        return r
    except httpx.HTTPError as e:
        st.error(f"Service indisponible ou demande refusée : {e}")
        st.stop()
profile=req("GET","/profil").json()
eq=st.sidebar.selectbox("Équipement",profile["equipements"])
scope=(token,eq)
if st.session_state.get("scope")!=scope:
    st.session_state.update(scope=scope,result=None)
st.caption(f"{profile['identite']} · {eq} · moteur {profile['mode']}")
upload=st.sidebar.file_uploader("Manuel PDF",type=["pdf"])
if upload and st.sidebar.button("Indexer le manuel"):
    st.sidebar.success(req("POST","/documents",data={"equipment":eq},files={"file":(upload.name,upload.getvalue(),"application/pdf")}).json())
q=st.text_area("Question","Que signifie le voyant orange P101 ?")
img=st.file_uploader("Photo du panneau",type=["png","jpg","jpeg","webp"])
history=st.checkbox("Consulter les dernières interventions")
ticket=st.checkbox("Préparer un brouillon de ticket")
if st.button("Consulter",type="primary"):
    st.session_state.result=req("POST","/question",json=dict(equipment=eq,question=q,historique=history,ticket=ticket,
        image=base64.b64encode(img.getvalue()).decode() if img else None)).json()
r=st.session_state.get("result")
if r:
    st.subheader("Réponse")
    st.text(r["reponse"])
    for i,s in enumerate(r["sources"],1):
        with st.expander(f"[{i}] {s['document']} · page {s['page']} · {s['type']}"):
            st.text(s["extrait"])
            st.download_button("Ouvrir le PDF",req("GET",f"/documents/{eq}/{s['document']}").content,s["document"],key=f"pdf{i}")
    if r["historique"]:
        st.dataframe(r["historique"],hide_index=True)
    if d:=r.get("brouillon"):
        st.subheader("Brouillon en attente de validation")
        st.text(d["title"]+"\n"+d["description"])
        for label,action in [("Approuver ce contenu","approuver"),("Annuler","annuler")]:
            if st.button(label):
                st.success(req("POST",f"/brouillons/{d['id']}/{action}").json())
                r["brouillon"]=None
if st.sidebar.button("Voir les tickets ouverts"):
    st.dataframe(req("GET","/tickets/"+eq).json(),hide_index=True)
