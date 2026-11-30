# Tests d’intégration MaintiDoc

Depuis la racine du projet, avec l’environnement Python et la configuration de démo préparés
selon le [guide de démarrage](../../README.md), démarrer la composition de test isolée.

~~~powershell
docker compose -p maintidoc-localtest --env-file .env.demo -f docker-compose.cpu.yml -f docker-compose.garage.yml -f docker-compose.local-test.yml up -d --wait
$env:MAINTIDOC_RUN_LOCAL_IT = '1'
.venv/Scripts/python -B -m pytest -q tests/unit tests/integration
~~~

Les tests démarrent des processus applicatifs locaux et utilisent le modèle de test.
Ils couvrent l’import, les citations et les droits, l’interface web, les compteurs
d’exploitation, les lectures MCP et l’approbation des tickets. L’essai SAN requiert les fichiers
locaux décrits dans le [README](../../README.md#démonstration-san-avec-un-manuel-local).
Les derniers contrôles
et les conditions de recette figurent dans le [suivi des phases](../../docs/execution.md).
