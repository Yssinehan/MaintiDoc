# Déploiement et reprise

## Topologie

Le projet `maintidoc-demo` expose Streamlit sur `127.0.0.1:8501`. L’API et le serveur MCP
communiquent en TLS sur le réseau privé. Le service d’inférence est le seul service à recevoir
le GPU dans l’override dédié. Les secrets résident dans `.env.demo` et `secrets/demo/`. Conserver
ces fichiers avec des permissions privées. Sur Linux, définir `MAINTIDOC_UID` et
`MAINTIDOC_GID` au compte non privilégié qui lit les clés de démonstration.

Vivacité et disponibilité sont séparées. Utiliser `docker compose ps` pour examiner les sondes.
L’API propose `/api/health` et `/api/ready`, le serveur MCP et l’inférence `/health` et
`/ready`. Les journaux d’audit PostgreSQL contiennent des identifiants et résultats techniques.

Dans Streamlit, le compte administrateur peut ouvrir l’onglet **Exploitation** pour consulter
les demandes et les événements d’audit agrégés des dernières 24 heures ainsi que l’état des imports.
Le [client Telegram de démonstration](telegram.md) se lance séparément avec un compte technicien.

## Génération Gemini dans la démo locale

Dans PowerShell, lancer la démo avec l’option `-WithGemini`, puis saisir la clé Gemini à la
première exécution. La saisie est masquée. Le fichier `secrets/demo/gemini_api_key.txt` reste
hors du dépôt et Docker l’expose uniquement au service d’inférence.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1 -WithGemini
```

La génération Gemini 3.5 Flash-Lite utilise la recherche locale de démonstration et peut
réemployer le corpus déjà indexé par cette démo. Le serveur envoie à Gemini la question,
les preuves autorisées retenues et, le cas échéant, les images. Utiliser le manuel SAN fictif
et des questions de test avec l’[offre gratuite de Gemini](https://aistudio.google.com/docs/terms#data-use-unpaid).
La limite de traitement, la validation des citations et l’approbation des tickets sont
appliquées par MaintiDoc. Sur une indisponibilité temporaire, le flux essaie Gemini 3.1 Flash-Lite
dans le même budget. Si la génération reste indisponible, MaintiDoc affiche des extraits cités
des documents accessibles ou signale l’absence d’extrait utilisable. Relancer la commande sans
`-WithGemini` pour revenir aux réponses de test.

## Interface sur Streamlit Community Cloud

Sélectionner `apps/ui/app.py` comme point d’entrée et Python 3.11 comme version de Python.
Streamlit Community Cloud installe les [dépendances de l’interface](../apps/ui/requirements.txt).
Héberger l’API FastAPI et ses services sur une infrastructure joignable depuis Streamlit.
L’URL de l’API doit être en HTTPS et présenter un certificat reconnu par le client.

Dans **Advanced settings → Secrets**, définir `API_URL` à la racine du fichier TOML.

```toml
API_URL = "https://api.example.org"
```

La clé Gemini est configurée sur le service d’inférence. Le [guide de déploiement Streamlit](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
décrit la sélection du dépôt, de la branche et du point d’entrée.

## GPU

Ajouter l’override GPU après les fichiers CPU, objet et application. Charger les cinq snapshots
du profil GPU dans le cache Hugging Face sous `models/` et renseigner leurs révisions dans le
fichier d’environnement privé. Vérifier la cohérence des révisions texte et image CLIP. L’image
GPU utilise Transformers et réserve un périphérique NVIDIA. Vérifier la mémoire et le temps de
chargement sur le matériel cible avec texte, photo et plusieurs figures avant une démonstration.

```powershell
docker compose -p maintidoc-demo --env-file .env.demo -f docker-compose.cpu.yml -f docker-compose.garage.yml -f docker-compose.application.yml -f docker-compose.gpu.yml config --quiet
docker compose -p maintidoc-demo --env-file .env.demo -f docker-compose.cpu.yml -f docker-compose.garage.yml -f docker-compose.application.yml -f docker-compose.gpu.yml up -d --build --wait
```

## Sauvegarde et restauration à froid

La commande arrête le projet de démonstration pour en capturer les volumes dans le même état.
Le manifeste consigne les empreintes SHA-256 et les identifiants des images. Ajouter
`--application` si les services applicatifs sont démarrés au moment de la capture et
`--mlflow` si MLflow participe à cette installation.

```powershell
python scripts/backup_demo.py backup data/processed/backups/demo-01 --application
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1
python scripts/backup_demo.py restore data/processed/backups/demo-01 maintidoc-restore-demo01
```

La restauration démarre un projet de données isolé. Vérifier les comptes, les demandes et tickets,
la disponibilité des collections et la lecture d’un objet repère. Pour la remise en service
applicative, reprendre les images et réglages du manifeste, puis brancher l’application sur ce
projet après contrôle. Garder les paramètres privés et les copies chiffrées dans le dispositif
de sauvegarde de l’environnement. La durée de rétention métier est à fixer avant publication.
