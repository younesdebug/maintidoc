"""Build the original, fictitious training corpus and its annotated reference panels."""
import io
import json
from pathlib import Path

import pymupdf as pdf
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parents[1]
TOPICS = [
    ("voyant orange", "ambre", "un relevé périodique est attendu", "relevé du compteur"),
    ("journal saturé", "violet", "le journal de suivi doit être archivé", "référence d'archive"),
    ("étiquette absente", "gris", "la référence de l'actif doit être confirmée", "photo de la plaque"),
    ("dossier incomplet", "bleu", "une pièce documentaire manque", "numéro de dossier"),
    ("alerte de calendrier", "jaune", "une visite planifiée arrive à échéance", "date de visite"),
    ("repère illisible", "gris", "le repère visuel doit être documenté", "photo du repère"),
    ("fiche en attente", "bleu", "une fiche attend sa revue", "identifiant de fiche"),
    ("compteur de cycles", "ambre", "un bilan des cycles est demandé", "total affiché"),
    ("lot en attente", "violet", "le lot documentaire attend son classement", "numéro de lot"),
    ("horloge décalée", "jaune", "les heures des traces sont à rapprocher", "heure affichée"),
    ("indice de version", "bleu", "une différence de version est signalée", "indice de révision"),
    ("registre indisponible", "gris", "le registre local est à identifier", "nom du registre"),
    ("avis de réception", "violet", "le dernier avis doit être rapproché du dossier", "référence de réception"),
    ("repère de tournée", "jaune", "la tournée documentaire attend sa saisie", "numéro de tournée"),
    ("contrôle visuel", "ambre", "une observation visuelle est attendue", "photo d'ensemble"),
    ("dossier clôturé", "bleu", "la trace de clôture est disponible", "identifiant de clôture"),
]
COLORS = dict(ambre="#ef931c", violet="#9666cd", gris="#91a2aa", bleu="#469ad4", jaune="#ecd14d")
EQUIPMENT = {"P-01": ("Pompe de circulation", "P"), "V-01": ("Ventilateur d'atelier", "V")}

def panel(equipment, code, color, number):
    im = Image.new("RGB", (620, 248), "#12293b")
    draw = ImageDraw.Draw(im)
    font = ImageFont.load_default(size=32)
    draw.text((24, 22), equipment+"   /   "+code, font=font, fill="white")
    for i in range(4):
        x = 55+i*140
        draw.rounded_rectangle((x, 110, x+82, 184), 10,
                               fill=COLORS[color] if (number >> i) & 1 else "#354956")
        draw.text((x+20, 195), "L"+str(i+1), fill="white", font=ImageFont.load_default(size=18))
    return im

def make():
    manifest = []
    for equip, (label, prefix) in EQUIPMENT.items():
        for i, (topic, color, meaning, field) in enumerate(TOPICS):
            code = prefix+str(101+i)
            name = f"{equip}_{code}.pdf"
            item = dict(equipment=equip, family=label, code=code, topic=topic, color=color,
                        meaning=meaning, field=field, name=name, version="1.0")
            manifest.append(item)
            im = panel(equip, code, color, (i+1)%16)
            stream = io.BytesIO()
            im.save(stream, format="PNG")
            document = pdf.open()
            for n in (1, 2):
                p = document.new_page(width=530, height=620)
                p.draw_rect((0,0,530,98),color=None,fill=(.06,.17,.24))
                p.insert_text((32,36), "MAINTIDOC    /    ATELIER SIMULÉ", color=(.64,.88,.85), fontsize=13)
                p.insert_text((32,76), f"{equip}   {label}", color=(1,1,1), fontsize=23)
                p.insert_text((32,141), f"{code}  |  {topic.capitalize()}", fontsize=20)
                if n==1:
                    paragraph = (f"Sur {equip}, le signal « {topic} » ({code}) signifie que {meaning}. "
                                 f"La couleur de référence est {color}.\n\n"
                                 f"Le technicien consigne le code et le contexte dans son dossier de suivi. "
                                 f"La page 2 précise la donnée à joindre au ticket.")
                    p.insert_textbox((33,168,496,302), paragraph, fontsize=13, lineheight=1.45)
                    p.insert_image((33,307,497,493), stream=stream.getvalue())
                    p.insert_text((33,525), f"Figure 1. Panneau simulé {equip}, code {code}, témoin {color}.", fontsize=11)
                else:
                    p.insert_text((33,182), "Tableau 1. Champs du constat", fontsize=15)
                    rows = [("Champ", "Valeur"), ("Équipement", equip), ("Code affiché", code),
                            ("Pièce à joindre", field), ("Destinataire", "référent "+label.lower())]
                    for j, row in enumerate(rows):
                        y=213+j*39
                        for x, right, value in [(33,222,row[0]),(222,498,row[1])]:
                            p.draw_rect((x,y,right,y+39), color=(.39,.47,.51), width=.7)
                            p.insert_text((x+9,y+24),value, fontsize=11)
                    p.insert_textbox((33,449,495,540), "Le ticket conserve l'observation et sa source. "
                                     "La décision d'intervention appartient au personnel habilité.", fontsize=12)
                p.insert_text((32,589), f"Document pédagogique fictif   /   v1.0   /   {code}                                  {n} / 2", fontsize=10)
            document.save(BASE/"data/manuals"/name, deflate=True)
            document.close()
            if code=="P101":
                im.save(BASE/"data/photos/panneau_P101.png")
    (BASE/"data/manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf8")

if __name__ == "__main__":
    make()
