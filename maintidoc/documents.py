"""Page-preserving PDF parser; full mode exposes LlamaIndex readers and nodes."""
import hashlib
import io
import re

import numpy as np
import pymupdf as pdf
from PIL import Image, ImageOps

def thumbnail(content):
    with Image.open(io.BytesIO(content)) as image:
        if image.width * image.height > 16_000_000:
            raise ValueError("Image trop grande.")
        return np.asarray(ImageOps.fit(image.convert("RGB"), (64,32)), dtype=float).flatten()/255

def extract(content, name, equipment, version="1.0", dense=False):
    digest = hashlib.sha256(content).hexdigest()
    if name.startswith("import_"):
        digest = "import-" + digest
    rows = []
    def add(page, kind, text, image=None):
        if text.strip():
            rows.append(dict(id=f"{equipment}:{digest}:{len(rows)}", doc=name, version=version,
                             equipment=equipment, page=page, kind=kind, text=text.strip(), image=image))
    with pdf.open(stream=content, filetype="pdf") as document:
        if document.needs_pass or not 1 <= len(document) <= 120:
            raise ValueError("Le PDF doit être déverrouillé et contenir 1 à 120 pages.")
        for page in document:
            n = page.number+1
            tables = page.find_tables().tables
            blocks = page.get_text("blocks")
            text = "\n".join(b[4].strip() for b in blocks if b[6]==0 and
                             not any(t.bbox[0]-2<= (b[0]+b[2])/2 <=t.bbox[2]+2 and
                                     t.bbox[1]-2<= (b[1]+b[3])/2 <=t.bbox[3]+2 for t in tables))
            if not text.strip() and not tables:
                try:
                    text=page.get_text(textpage=page.get_textpage_ocr(language="eng",full=True))
                except RuntimeError:
                    text=""
            if dense and text.strip():
                from llama_index.core.schema import Document
                from llama_index.core.node_parser import SentenceSplitter
                chunks=[node.text for node in SentenceSplitter(chunk_size=320,chunk_overlap=40).get_nodes_from_documents([Document(text=text)])]
            else:
                words=text.split()
                chunks=[" ".join(words[i:i+280]) for i in range(0,len(words),240)]
            for chunk in chunks:
                add(n,"texte",chunk)
            for table in tables:
                grid=table.extract()
                add(n,"tableau","\n".join(" | ".join(str(x or "") for x in row) for row in grid))
            for image in page.get_image_info(xrefs=True):
                if not image["xref"]:
                    continue
                blob=document.extract_image(image["xref"])["image"]
                captions=re.findall(r"(?im)^Fig(?:ure)?\.?\s*\d+[^\n]*",page.get_text())
                add(n,"figure"," ".join(captions) or f"Illustration du document {name}, page {n}.",blob)
    if not rows:
        raise ValueError("Aucun contenu exploitable dans ce PDF.")
    return rows
