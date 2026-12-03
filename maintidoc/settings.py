import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
STATE = Path(os.environ.get("MAINTIDOC_STATE", ROOT / "runtime"))
STATE.mkdir(parents=True, exist_ok=True)
DB = STATE / "atelier.sqlite3"
MODE = os.environ.get("MAINTIDOC_MODE", "local")
EQUIPMENT = {"P-01", "V-01"}
ACCESS = {"technicien": EQUIPMENT, "visiteur": {"V-01"}}

def allow(user, equipment):
    if equipment not in ACCESS.get(user,set()):
        raise PermissionError("Accès refusé à cet équipement.")
