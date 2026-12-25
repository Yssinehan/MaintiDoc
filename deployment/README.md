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

## Génération locale avec Ollama

`scripts/start_demo.ps1` relie le service d’inférence au serveur Ollama du poste. La question et
les extraits du manuel ne sont envoyés à aucun service de génération externe.

```powershell
ollama pull qwen2.5:1.5b
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1
```

Utiliser `-Model <nom>` pour choisir un autre modèle texte installé. Sur un poste sans GPU dédié,
vérifier que la réponse tient dans le budget de 60 secondes par demande.

1. PostgreSQL recherche les mots exacts et Qdrant les vecteurs de démonstration. Le service fusionne les classements.
2. Le modèle reçoit au plus trois extraits et rédige une réponse courte.
3. Le serveur rattache chaque phrase à l’extrait dont elle reprend les termes et retire les phrases sans appui.
4. Sans phrase appuyée, MaintiDoc s’abstient. Si Ollama est arrêté, il affiche des extraits cités du manuel.

Ce contrôle compare des mots et des codes. Il ne détecte pas toutes les erreurs de sens. Le modèle
texte n’analyse pas les photos. MaintiDoc le signale et répond avec le manuel.

## Interface sur Streamlit Community Cloud

Sélectionner `apps/ui/app.py` comme point d’entrée et Python 3.11 comme version de Python.
Streamlit Community Cloud installe les [dépendances de l’interface](../apps/ui/requirements.txt).
Héberger l’API FastAPI et ses services sur une infrastructure joignable depuis Streamlit.
L’URL de l’API doit être en HTTPS et présenter un certificat reconnu par le client.

Dans **Advanced settings → Secrets**, définir `API_URL` à la racine du fichier TOML.

```toml
API_URL = "https://api.example.org"
```

Le [guide de déploiement Streamlit](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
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
