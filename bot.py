"""Private Telegram conversations mapped to locally provisioned keys."""
import base64
import json
import os

import httpx
from telegram.ext import Application,CommandHandler,MessageHandler,filters

API=os.getenv("API_URL","http://localhost:8000")
# Each private Telegram ID has its own assigned demo account; keys live outside Git.
ACCOUNTS=json.loads(os.environ["TELEGRAM_ACCOUNTS"])
if len(set(ACCOUNTS.values()))!=len(ACCOUNTS):
    raise ValueError("Associe une identité applicative distincte à chaque compte Telegram.")

async def handle(update,ctx):
    user=update.effective_user
    msg=update.effective_message
    if update.effective_chat.type!="private" or str(user.id) not in ACCOUNTS:
        await msg.reply_text("Compte privé non associé à MaintiDoc.")
        return
    headers={"Authorization":"Bearer "+ACCOUNTS[str(user.id)]}
    raw=msg.text or msg.caption or ""
    cmd,_,arg=raw.partition(" ")
    cmd=cmd.split("@")[0]
    equip=ctx.user_data.get("equip","P-01")
    async with httpx.AsyncClient(base_url=API,headers=headers,timeout=300) as client:
        async def api(method,path,**kw):
            r=await client.request(method,path,**kw)
            r.raise_for_status()
            return r.json()
        try:
            if cmd=="/start":
                profile=await api("GET","/profil")
                equip=ctx.user_data["equip"]=profile["equipements"][0]
                text=f"Équipement {equip}. /equip ID · /ask question · photo avec légende · /history · /tickets · /create_ticket question · /approve ID · /cancel ID"
            elif cmd=="/equip":
                if arg.strip() not in (await api("GET","/profil"))["equipements"]:
                    raise ValueError("Équipement inaccessible.")
                ctx.user_data["equip"]=arg.strip()
                text="Équipement actif : "+arg.strip()
            elif cmd in ("/history","/tickets"):
                path="historique" if cmd=="/history" else "tickets"
                rows=await api("GET",f"/{path}/{equip}")
                text="\n".join(" · ".join(map(str,r.values())) for r in rows) or "Aucun enregistrement."
            elif cmd in ("/approve","/cancel"):
                if not arg.strip().isalnum():
                    raise ValueError("Précise l’identifiant du brouillon.")
                action="approuver" if cmd=="/approve" else "annuler"
                text=str(await api("POST",f"/brouillons/{arg.strip()}/{action}"))
            else:
                photo=None
                if msg.photo:
                    file=await msg.photo[-1].get_file()
                    if (file.file_size or 0)>4_000_000:
                        raise ValueError("Photo limitée à 4 Mo.")
                    photo=base64.b64encode(await file.download_as_bytearray()).decode()
                question=arg.strip() if cmd.startswith("/") else raw
                if not question and not photo:
                    raise ValueError("Envoie une question ou une photo avec une légende.")
                r=await api("POST","/question",json=dict(equipment=equip,question=question or "Que signifie ce voyant ?",image=photo,ticket=cmd=="/create_ticket"))
                text=r["reponse"]+"\n"+"\n".join(f"[{i}] {s['document']} p. {s['page']}" for i,s in enumerate(r["sources"],1))
                if r["historique"]:
                    text+="\n"+"\n".join(x["date"]+" · "+x["observation"] for x in r["historique"])
                if d:=r["brouillon"]:
                    text+=f"\nBrouillon : {d['title']}\n{d['description']}\n/approve {d['id']}\n/cancel {d['id']}"
        except (httpx.HTTPError,ValueError) as e:
            text=f"Demande refusée ou indisponible : {e}"
    await msg.reply_text(text[:4096])

if __name__=="__main__":
    app=Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(MessageHandler(filters.TEXT|filters.PHOTO,handle))
    app.run_polling()
