"""Per-install secrets, generated before starting services; never committed."""
import json
import os
import secrets
from .settings import STATE

def setup():
    path=STATE/"accounts.json"
    if not path.exists():
        temp=STATE/("."+secrets.token_hex(8))
        fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,"w") as f:
            json.dump({k:secrets.token_urlsafe(32) for k in ("technicien","visiteur","signing")},f)
        try:
            os.link(temp,path)
        except FileExistsError:
            pass
        finally:
            temp.unlink()
    keys=json.loads(path.read_text())
    os.environ["MAINTIDOC_SIGNING_KEY"]=keys["signing"]
    return keys
