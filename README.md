# MaintiDoc
https://jnziuxs2csm6hcequinv53.streamlit.app/

MaintiDoc aide les techniciens à consulter des manuels de maintenance, à ouvrir les sources et à
préparer des tickets soumis à approbation humaine.

## Architecture

| Composant | Rôle |
| --- | --- |
| [Tableau de bord](apps/ui/app.py) | Affiche les formulaires, les preuves et les décisions d’approbation. |
| [API](services/api/app.py) | Relie les routes de [session](services/api/session.py), de [demandes et tickets](services/api/requests.py) et d’[administration](services/api/admin.py). |
| [Workflow](core/workflow/graph.py) | Coordonne la recherche des preuves autorisées, la génération, la vérification des citations et l’approbation des tickets. |
| [Inférence](services/inference/app.py) et [maintenance](services/mcp_maintenance/server.py) | Fournissent des réponses de modèle ou les opérations de maintenance appelées via MCP. |
| [Ingestion](core/ingestion/worker.py) | Extrait le texte et les figures des PDF, lance l’OCR si nécessaire et indexe les éléments. |

PostgreSQL conserve les droits, l’état des demandes et les tickets. Qdrant indexe les éléments
documentaires. Garage conserve les fichiers dans un stockage objet privé.

- **Question** → tableau de bord → API → recherche des passages autorisés → modèle → vérification des citations.
- **Ticket** → brouillon → approbation de la version affichée → création via MCP → confirmation avec l’identifiant du ticket.

## Démonstration locale sous Windows

Prérequis pour cette commande : Docker Desktop en mode Linux, Docker Compose, Python 3.11.

```powershell
py -3.11 -m venv .venv
.venv/Scripts/python -m pip install "cryptography>=45,<51"
powershell -ExecutionPolicy Bypass -File scripts/start_demo.ps1
```

Les réponses sont générées sur le poste par Ollama. Installer Ollama, puis les modèles avec `ollama pull bge-m3` et
`ollama pull qwen2.5:1.5b` avant la dernière commande. Le [guide de déploiement](deployment/README.md#génération-locale-avec-ollama)
décrit le choix du modèle. Ajouter `-Fixture` pour utiliser des réponses de test déterministes sans modèle.

Ouvrir [MaintiDoc](http://127.0.0.1:8501). Les identifiants de démonstration sont `tech-pumps`,
`tech-compressors`, `manager-demo` et `admin-demo`. Leurs mots de passe sont dans `.env.demo`.
Le démarrage génère les certificats, applique les migrations et charge les données fictives.

1. Se connecter avec `tech-pumps` et sélectionner **Consulter l’historique** pour `DEMO-P01`.
2. Choisir **Préparer un ticket**, saisir une description et cocher l’historique. Relire le
   brouillon et approuver. Vérifier l’identifiant affiché.
3. Tester une photo ambiguë et demander un document absent. Essayer ensuite le même équipement
   avec `tech-compressors` pour constater le refus.
4. Importer un manuel synthétique avec `admin-demo` dans **Importer un manuel**. Attendre sa
   publication, puis vérifier les citations avec un compte qui a accès à ce manuel.

Le profil de démonstration comprend PostgreSQL, Qdrant et Garage. MLflow démarre
avec la démo sur http://127.0.0.1:5000. Ajouter `-WithoutMlflow` pour s’en passer. Le fichier `docker-compose.cpu.yml` documente
le profil AIStor. Le repli Garage emploie son propre volume et les volumes AIStor restent
disponibles pour un démarrage ultérieur avec une licence valide.

### Démonstration SAN avec un manuel local

Pour rejouer le pilote SAN avec le manuel pédagogique autorisé, placer sa copie locale dans
`docs/MaintiDoc_SAN/Manuel_Maintenance_SAN_Projet_Integrateur.pdf`. Exécuter
`.venv/Scripts/python -m pip install -c requirements.lock.txt -e .`, puis
`.venv/Scripts/python -m scripts.prepare_san` pour générer le PDF de neuf pages à importer sous
`data/processed/san/Manuel_Maintenance_SAN_pages.pdf`. Dans Streamlit, se connecter avec
`admin-demo`, ouvrir **Importer un manuel**, utiliser la famille `san` et autoriser `grp-pumps`.
Interroger ensuite le manuel avec `tech-pumps` et l’équipement fictif `SAN-LAB-2000`.
Le manuel et les documents sources restent locaux. Les tests standards génèrent leurs propres PDF.

## Corpus autorisé et inférence

Renseigner le registre de corpus et les droits avant import. L’API d’administration accepte un
PDF natif ou scanné, jusqu’à 50 Mo et 200 pages. Les photos JPEG, PNG et WebP sont réencodées
sans EXIF et limitées à 10 Mo. Les routes d’import et de suivi renvoient un identifiant de job.

Le profil GPU requiert un hôte NVIDIA et des snapshots de modèles déjà mis en cache dans
`models/`. Fournir les révisions immuables indiquées par `docker-compose.gpu.yml`. Valider les
licences du corpus, des poids, du moteur PDF et du stockage pour la distribution prévue.
[Préparation GPU et restauration](deployment/README.md)

## Déploiement de l’interface

Le [guide Streamlit Community Cloud](deployment/README.md#interface-sur-streamlit-community-cloud)
indique le point d’entrée, les dépendances et l’URL de l’API à configurer.

## Client Telegram

Le [client de démonstration](deployment/telegram.md) permet de poser une question, d’envoyer une
photo et de consulter l’historique d’un équipement depuis un chat privé autorisé.

## Vérifications

```powershell
.venv/Scripts/python -m pip install -c requirements.lock.txt -e ".[dev,ui]"
.venv/Scripts/python -B -m pytest -q tests/unit
.venv/Scripts/python -B scripts/setup_demo.py
docker compose --env-file .env.demo config --quiet
```

Les commandes d’intégration, critères de clôture et résultats observés sont consignés dans
[le suivi des phases](docs/execution.md). Les instructions de recette et les données restent
distinctes des fixtures. [Cahier des charges](docs/cahier_des_charges.md) ·
[Sujet](docs/sujet.md) · [Protocole d’évaluation](evaluation/README.md)
