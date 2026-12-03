"""Start the local demo. python demo.py --keys prints this installation's keys."""
import sys
from maintidoc.access import setup

if __name__=="__main__":
    keys=setup()
    print("Identifiants locaux de cette installation. Conserve-les sur ton poste.",flush=True)
    for role in ("technicien","visiteur"):
        print(role,keys[role],flush=True)
    if "--keys" not in sys.argv:
        import uvicorn
        print("MaintiDoc : http://127.0.0.1:8000",flush=True)
        uvicorn.run("maintidoc.api:app",host="127.0.0.1",port=8000)
