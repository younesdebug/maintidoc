# MaintiDoc

**Younes Radouani · EMSI Casablanca · 5IA G2**  
Projet intégrateur d’IA générative multimodale et agentique du Pr Mohamed Youssfi.

Un technicien montre un panneau, vérifie ce que dit le manuel et consulte les interventions précédentes. Il peut ensuite relire un brouillon et approuver la création d’un ticket. Les sources s’ouvrent à partir du nom du PDF et du numéro de page.

[Note technique et scénario de soutenance](docs/Note_technique.pdf) · [Manuel du panneau P101](data/manuals/P-01_P101.pdf) · [Image pour la démonstration](data/photos/panneau_P101.png)

## Lancer la démonstration sur Windows

Utiliser Python 3.12, la version testée. Dans PowerShell, depuis le dossier qui contient ce README, lancer les trois commandes suivantes. La première installation requiert Internet.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py
```

Ouvrir **http://127.0.0.1:8000** et coller la clé **technicien** affichée dans le terminal. Le premier démarrage indexe les 32 PDF. Sur macOS ou Linux, utiliser `python3.12 -m venv .venv`, puis `.venv/bin/python` pour les deux commandes suivantes. Fermer la console arrête le serveur. Les tickets sont conservés dans `runtime/`.

### Le parcours à montrer au professeur

1. Sélectionner **P-01**. Demander **« Que signifie le voyant orange P101 ? »**. La page 1 indique qu’un relevé périodique est attendu. Télécharger la source **P-01_P101.pdf** pour comparer la réponse avec la phrase originale.
2. Demander **« Quelle pièce joindre pour P101 ? »**. Le tableau de la page 2 donne **« relevé du compteur »**.
3. Joindre **data/photos/panneau_P101.png**, demander **« Que signifie ce voyant ? »** et cocher l’historique et la préparation du brouillon. Vérifier le dernier événement du **3 novembre 2026** et relire le constat affiché.
4. Cliquer **Approuver ce contenu**, puis **Tickets ouverts**. Le même brouillon a un identifiant unique, même si l’approbation est envoyée deux fois.
5. Essayer une image blanche ou le code **P999**. Le système demande une précision. Ouvrir une session **visiteur** pour vérifier que seul **V-01** est proposé.

Le profil **local** utilise la recherche lexicale, un reranker entraîné et la comparaison d’images de référence. Il fonctionne sans GPU, sans compte Telegram et sans téléchargement de poids une fois les dépendances installées. Il restitue des extraits du manuel. La photo de démonstration est une illustration synthétique.

## Lancer le profil IA du cahier des charges

Le profil **dense** utilise LlamaIndex et PyMuPDF pour les passages et les figures, BGE-M3 pour les embeddings textuels, CLIP pour les images et Qwen via Ollama pour la description et la sélection de preuves. LangChain et LangGraph orchestrent la consultation. Streamlit et le bot appellent la même API FastAPI.

Installer Docker avec Compose v2. Prévoir un téléchargement initial de plusieurs gigaoctets pour les modèles et bibliothèques. Dans PowerShell, initialiser le fichier de configuration et remplacer la valeur vide de `DB_PASSWORD` par une chaîne alphanumérique aléatoire avant le premier démarrage.

```powershell
Copy-Item .env.example .env
docker compose up -d --build postgres ollama api web
docker compose exec ollama ollama pull qwen2.5:3b
docker compose exec ollama ollama pull qwen2.5vl:3b
docker compose exec api python -m maintidoc.dense
docker compose exec api python demo.py --keys
```

Attendre la fin de l’indexation. Ouvrir **http://127.0.0.1:8501** pour Streamlit. L’API et le client Web léger sont sur **http://127.0.0.1:8000**. Les deux clients disposent du chargement de PDF et de photo. `docker compose stop` arrête les services en conservant les volumes.

**Les deux index du professeur.** L’annexe de la première partie demande PGVector, activé par défaut. La feuille de route cite Qdrant. Pour l’utiliser, régler `VECTOR_BACKEND=qdrant` dans `.env`, exécuter `docker compose --profile qdrant up -d`, puis relancer l’indexation dense. Les documents restent filtrés par équipement sur les deux moteurs.

**Base livrée.** Lors de la première création du volume PostgreSQL, `db/10-demo.sql.gz` initialise l’extension et la table `demo_passages` avec 128 passages, métadonnées et vecteurs lexicaux de dimension 128. L’index sémantique `maintidoc` est construit séparément par la commande d’indexation ci-dessus avec BGE-M3 (1024 dimensions) et CLIP (512). Deux vérifications possibles :

```sh
docker compose exec postgres psql -U maintidoc -d maintidoc -c "select kind,count(*) from demo_passages group by kind"
docker compose exec api python -m tools.pg_demo P-01 "relevé du compteur P101"
```

**Telegram.** Utiliser un bot dont on possède le jeton. Dans le fichier local `.env`, renseigner `TELEGRAM_BOT_TOKEN` et `TELEGRAM_ACCOUNTS` avec un objet JSON qui associe l’identifiant numérique du compte privé à sa clé applicative. Exemple de forme : `{"123456":"CLE_TECHNICIEN_LOCALE"}`. Démarrer avec `docker compose --profile telegram up -d telegram`. Commandes : `/start`, `/equip P-01`, `/ask`, envoi de photo avec légende ou `/analyze`, `/history`, `/tickets`, `/create_ticket`, `/approve ID`, `/cancel ID`. Chaque identité de démonstration est réservée à une personne. Le profil visiteur est en lecture seule.

## Entraînement, tests et résultats

```sh
python -m unittest discover -s tests -v
python -m tools.train
```

Le fichier **data/adaptation.jsonl.gz** contient 1 296 paires question–passage annotées automatiquement à partir du code, de la page et du type de source. Le modèle est une régression logistique sur sept signaux de pertinence. Ses poids figurent dans **data/reranker.json**. Les 144 requêtes de test portent sur huit notices différentes des vingt-quatre utilisées à l’entraînement. Les formulations se répètent entre les codes. Les scores décrivent cette tâche synthétique avec un code connu.

| Recherche locale | nDCG@5 | MRR@10 |
|---|---:|---:|
| Recouvrement lexical | 0,7468 | 0,7022 |
| Règles initiales | 1,0000 | 1,0000 |
| Reranker entraîné | 1,0000 | 1,0000 |

Le classement appris rejoint la référence par règles sur ce jeu. Aucune amélioration au-delà des règles n’y a été mesurée. La latence de classement seule et les conditions de mesure figurent dans **docs/evaluation.json**. Les tests du parcours local couvrent l’API, l’import PDF, la photo, MCP via stdio, le contrôle d’accès, l’expiration, l’annulation et la concurrence. Le profil Docker avec les modèles téléchargés et le transport Telegram nécessitent une validation sur un poste équipé. Le bot requiert un vrai jeton et un compte associé.

### Fine-tuning d’un Transformer multilingue

Pour comparer un véritable cross-encoder préentraîné avec sa version ajustée, lancer `docker compose exec api python -m tools.finetune --epochs 1`. Le script entraîne mMARCO MiniLM avec PyTorch et AdamW sur les paires fournies. Il mesure le modèle avant et après sur les mêmes 144 questions, puis sauvegarde les poids et les métriques dans `/state/cross-encoder-v1`. Renseigner `RERANKER_PATH=/state/cross-encoder-v1` dans `.env` et exécuter `docker compose up -d api` pour utiliser ces poids. Cette expérience neuronale demande le téléchargement du checkpoint et du temps de calcul. Les scores du tableau concernent uniquement le reranker léger réellement entraîné.

## Organisation

| Chemin | Rôle |
|---|---|
| `maintidoc/documents.py`, `dense.py` | Lecture et découpage des pages, tableaux et images, embeddings et stockage |
| `maintidoc/retrieval.py`, `service.py` | Routage, classement, sources et demandes de précision |
| `maintidoc/mcp_*.py`, `tickets.py` | Historique, brouillons, validation signée et idempotence |
| `maintidoc/api.py`, `streamlit_app.py`, `web.html`, `bot.py` | API, clients Web et messagerie |
| `tools/corpus.py`, `tools/train.py`, `tools/pg_demo.py` | Régénération du corpus, adaptation du reranker, export PGVector |
| `data/manuals/`, `data/photos/` | Notices originales de formation et panneau simulé |
| `docs/Note_technique.pdf` | Architecture, résultats, limites et déroulé oral |

Les deux équipements, les événements et les panneaux sont fictifs. Le système n’envoie aucune commande à une machine. Si le corpus est régénéré, relancer l’entraînement et l’export dans un état local vierge pour mettre à jour les identifiants des passages. Les nouveaux PDF restent dans l’installation locale.
