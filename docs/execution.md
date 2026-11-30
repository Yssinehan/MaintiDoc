# Suivi des phases de MaintiDoc

Vérifications locales des 27 et 28 novembre 2026 sur Windows, avec Docker Desktop en mode Linux.
Les critères de recette figurent dans le [cahier des charges](cahier_des_charges.md).

| Phase | Résultat observé et reste à valider |
| --- | --- |
| 1. Infrastructure | PostgreSQL, Qdrant et Garage ont conservé les données témoins après redémarrage. Qdrant a refusé une clé invalide et Garage une lecture S3 anonyme. Garage sert de repli après le rejet de la licence AIStor. Le contrôle GPU a échoué dans WSL faute d’adaptateur NVIDIA. |
| 2. Ingestion et OCR | Tesseract `fra+eng` a reconnu du texte sur une image de test bilingue. L’extraction de la copie du manuel SAN a produit 141 blocs de texte, 9 tableaux et 16 éléments visuels sur 9 pages. Les quatre PNG ont passé la validation d’image. |
| 3. Recherche | Le manuel SAN est indexé dans la démo pour `grp-pumps`. L’ouverture d’une citation de la page 1 a répondu HTTP 200 pour `tech-pumps` et HTTP 403 pour `tech-compressors`. Les mesures de recherche avec les encodeurs réels restent à effectuer. |
| 4. Réponses et citations | Le modèle `fixture` a cité la page 1 du manuel SAN et demandé une clarification sur un PNG fourni. L’inférence Qwen2.5-VL et la pertinence de ses réponses restent à tester sur le matériel cible. |
| 5. Workflow | Les tests ont confirmé la reprise LangGraph depuis PostgreSQL, la révocation vérifiée à la reprise et les plafonds de 3 appels MCP, 6 appels modèle et 60 secondes actives. |
| 6. MCP et tickets | Les deux lectures MCP fonctionnent dans la démo Docker. Les tests sur la base isolée ont confirmé les refus sans approbation valide, après modification du brouillon, à l’expiration de l’approbation et après révocation. Deux approbations concurrentes et le rejeu avec la même clé ont confirmé un seul ticket. L’interruption du service puis sa reprise ont été exercées. |
| 7. Interface | Streamlit a répondu HTTP 200 sur `127.0.0.1:8501`. Le parcours de connexion et de consultation d’historique a réussi dans le test Streamlit. |
| 8. Reranker et MLflow | MLflow a relu le run `4ec056e8ab234cd8af15fc0566ee9807` et son artefact après redémarrage. La comparaison A/B/C attend des partitions vérifiées, des candidats figés et 800 à 1 500 triplets annotés. |
| 9. Sécurité et recette | 17 tests unitaires et d’intégration ont réussi, ainsi que 7 sous-tests. La recette complète, dont les contrôles d’injection sur modèle réel et les 150 scénarios, reste à exécuter. |
| 10. Déploiement et démonstration | La restauration CPU et MLflow a démarré sur des volumes distincts et a permis de relire le run et son artefact. La réception reste conditionnée à la recette applicative et à la validation GPU. |

## Vérification des sept points de la feuille de route

Contrôles effectués sur la démo Windows avec Docker Desktop et le moteur d’inférence de test.

| Point du plan | Vérification et travail restant |
| --- | --- |
| 1. Stockage vectoriel | Qdrant conserve les index texte et image séparés. PostgreSQL et Garage portent les droits et les fichiers. Le manuel SAN a été publié et ses citations ont été ouvertes avec le compte autorisé. |
| 2. Recherche | Ingestion PDF, OCR, tableaux, fusion des résultats et contrôle d’accès aux citations exercés dans la démo. La contribution multimodale et les scores de classement attendent le corpus annoté et les encodeurs du profil réel. |
| 3. Orchestration | LangGraph reprend l’état depuis PostgreSQL. Les tests couvrent les clarifications et les limites de 3 appels MCP, 6 appels génératifs et 60 secondes actives. |
| 4. MCP | Les deux lectures de maintenance, la préparation de ticket, l’approbation et le rejeu idempotent ont été exercés sur les données fictives. |
| 5. Sécurité | L’authentification, l’isolation entre groupes, la révocation et le contrôle des approbations ont été exercés. La recette de sécurité complète avec le modèle réel reste ouverte. |
| 6. Évaluation | Les six exemples de développement passent la validation de format et sont rejetés par le contrôle de recette. Les 150 scénarios annotés et les 800 à 1 500 triplets vérifiés nécessaires à l’adaptation restent à réunir. Les scores A/B/C, la qualité des citations et la latence du profil réel restent à mesurer. |
| 7. Produit et déploiement | La démo Compose contient Streamlit, les services applicatifs et MLflow. L’onglet Exploitation présente des compteurs agrégés réservés aux administrateurs. Le client Telegram a passé les tests simulés. Un essai réel requiert un bot et un chat privés configurés. |

Le profil d’inférence réel requiert le cache des modèles et un hôte NVIDIA. L’hôte Windows
observé expose un adaptateur AMD Radeon Vega 8. Le [guide du client Telegram](../deployment/telegram.md)
et le [protocole d’évaluation](../evaluation/README.md) décrivent les vérifications restantes.

Les images API et Streamlit ont été reconstruites. Après relance locale, Streamlit a répondu HTTP 200.
Le test dans le conteneur UI a affiché les tableaux d’exploitation pour l’administrateur et a
obtenu HTTP 403 avec un compte technicien. Le module Telegram est disponible dans cette image.

### Parcours de soutenance sur la démo locale

1. Présenter le manuel SAN et la provenance d’un passage extrait.
2. Poser une question documentaire avec le compte autorisé, puis ouvrir la citation.
3. Soumettre une photo ambiguë et montrer la clarification.
4. Consulter l’historique de DEMO-P01, relire le brouillon et vérifier l’identifiant après approbation.
5. Montrer le refus du compte de l’autre groupe et le résultat du test de rejeu.
6. Présenter les compteurs d’exploitation et le suivi MLflow, avec l’état de l’évaluation.
7. Montrer les sondes Docker, la procédure de restauration et le client Telegram si son chat a été configuré.

## Reproduire les vérifications

Le [pilote SAN du 30 novembre](../evaluation/san_pilot.md) a exécuté 11 demandes avec
Gemini et la recherche de démonstration. Il a confirmé 2 réponses sourcées et 2 abstentions
attendues. Les autres résultats incluent des passages manquants et des indisponibilités Gemini.
L’extracteur et le manuel publié rattachent les cinq légendes de figures à leurs images.
L’API redéployée a sélectionné FIG-02 en premier pour une question qui la mentionne.
La réponse générée avec la photo et le test d’injection restent à confirmer après les
échecs du service d’inférence. La suite finale en environnement isolé a réussi 27 tests
et 7 sous-tests avec le moteur de test. Le client Qdrant a émis un avertissement pour la
connexion HTTP locale utilisée par cette suite.

Depuis `maintidoc/`, avec Python 3.11 et l’environnement de démonstration préparé selon le
[guide de démarrage](../README.md). Le script de persistance redémarre les services du projet
isolé `maintidoc-localtest`. Exécuter ce contrôle avant les tests d’intégration.

```powershell
docker compose --env-file .env.demo config --quiet
docker compose -p maintidoc-localtest --env-file .env.demo -f docker-compose.cpu.yml -f docker-compose.garage.yml -f docker-compose.local-test.yml up -d --wait
.venv/Scripts/python -B scripts/check_data_services.py
.venv/Scripts/python -B -m pytest -q tests/unit
$env:MAINTIDOC_RUN_LOCAL_IT = '1'
.venv/Scripts/python -B -m pytest -q tests/integration/test_runtime.py
```

Le parcours MCP utilise le SDK 2.3.0 sur TLS. L’API publie les métadonnées de découverte OAuth et
le serveur vérifie l’hôte déclaré dans l’URL MCP. Les essais de création utilisent la base isolée.
Les tests d’intégration utilisent les comptes de démonstration et le modèle `fixture`.

Pour régénérer le PDF SAN sous un autre nom, exécuter la commande suivante. Le script copie les
pages du manuel et sa pagination en écartant la pièce jointe « Content Credentials ».

```powershell
.venv/Scripts/python -B -m scripts.prepare_san --output data/processed/san/Manuel_Maintenance_SAN_autre_copie.pdf
```

La procédure utilise `scripts/backup_demo.py backup` et `scripts/backup_demo.py restore`. Le
[guide de déploiement](../deployment/README.md) décrit le choix du projet de restauration et du
profil MLflow. Le [protocole d’évaluation](../evaluation/README.md) décrit les mesures à effectuer
sur les données annotées.
