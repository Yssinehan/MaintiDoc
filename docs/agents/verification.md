# Vérification et qualité des résultats

## Contrôles locaux

Exécuter les commandes depuis `maintidoc/`. Utiliser le Python de l’environnement du projet. Ajouter `-k '<motif>'` pour isoler un test, puis élargir aux contrats et appels affectés.

| Changement | Contrôle pertinent |
| --- | --- |
| Enveloppe de réponse | `python -B -m unittest discover -s tests/unit -p 'test_response_contract.py'` |
| Logique Python | `python -B -m pytest -q tests/unit` |
| Style Python | `python -m ruff check <chemins>` avec l’extra `dev` installé et les chemins modifiés renseignés |
| Configuration de la démo | `docker compose --env-file .env.demo config --quiet` |
| Parcours API, droits, MCP, reprise ou ingestion | `python -B -m pytest -q tests/integration/test_runtime.py` avec les prérequis ci-dessous |
| Documentation | Vérifier les liens locaux, les chemins et les commandes modifiées, puis relire les consignes depuis le point d’entrée. |

Pour l’intégration, utiliser une instance de test isolée avec PostgreSQL, Qdrant et Garage. La [surcharge de test](../../docker-compose.local-test.yml) publie leurs ports sur la boucle locale et doit suivre les fichiers CPU et Garage dans la composition. Activer `$env:MAINTIDOC_RUN_LOCAL_IT = '1'` dans le processus qui lance pytest. Le [test d’intégration](../../tests/integration/test_runtime.py) prépare la base de démonstration et lance les processus applicatifs locaux avec le modèle `fixture`. Rapporter les tests ignorés comme tels.

## Réponses de MaintiDoc

- Valider la sortie avec le [contrat Pydantic](../../schemas/response.py). Pour chaque affirmation de maintenance, vérifier que la citation renvoie à l’élément récupéré et autorisé, à la bonne version et à la bonne page, et que cet élément soutient effectivement l’affirmation.
- Séparer ce qui est visible dans une photo, ce qui est établi par la documentation et ce qui reste une hypothèse. Demander une précision ciblée pour une photo ambiguë. Utiliser `insufficient_evidence` quand les sources manquent ou que leur contradiction empêche de répondre.
- Pour un ticket, vérifier le statut d’approbation et l’identité du brouillon. Annoncer la création après confirmation d’un `ticket_id` par le service de maintenance.
- Pour une modification de recherche, de prompt ou de modèle, rejouer selon le périmètre les cas de preuve présente ou absente, de contradiction, de révocation d’accès, de photo ambiguë et de sortie invalide. Suivre le [protocole d’évaluation](../../evaluation/README.md) pour toute mesure publiée.

## Compte rendu de l’assistant de développement

Commencer par le résultat demandé. Indiquer les fichiers clés et les checks réellement exécutés avec leur résultat. Signaler les tests ignorés, les prérequis manquants et les hypothèses qui affectent l’usage. Pour un gain mesuré, préciser le profil, la référence et la métrique. Pour une revue, donner le défaut vérifiable, son impact et le fichier ou la ligne concernés.
