# Contexte et navigation

## Points d’entrée

| Sujet | Fichiers à consulter |
| --- | --- |
| Interface et requêtes HTTP | [Streamlit](../../apps/ui/app.py), [application API](../../services/api/app.py), [demandes](../../services/api/requests.py), [administration](../../services/api/admin.py), [contrat de réponse](../../schemas/response.py) |
| Parcours documentaire, reprises et budgets | [Graphe](../../core/workflow/graph.py), [état](../../core/workflow/state.py) |
| Importation, OCR et recherche | [Extraction](../../core/ingestion/extract.py), [worker](../../core/ingestion/worker.py), [recherche](../../core/retrieval/search.py) |
| Prompts et modèle | [Consignes communes](../../prompts/common_v1.yaml), [prompts par tâche](../../prompts/), [contrat d’inférence](../../schemas/inference.py), [service](../../services/inference/app.py) |
| Identité, approbation et maintenance | [Identité](../../core/security/identity.py), [approbation](../../core/security/approvals.py), [serveur MCP](../../services/mcp_maintenance/server.py) |
| Démonstration et évaluation | [Démarrage](../../README.md), [déploiement](../../deployment/README.md), [protocole d’évaluation](../../evaluation/README.md) |

## Limiter le contexte envoyé à l’assistant

1. Relever le livrable, les contraintes et le résultat attendu. Chercher le symbole ou le comportement depuis son point d’entrée avec `rg -n`, puis ouvrir la définition, les appels concernés et un test représentatif.
2. Élargir la recherche si le comportement reste incertain. Limiter l’affichage par chemin, motif et nombre de lignes avant de lire un fichier long. Pour un journal, commencer par le code de sortie, le premier échec utile et les lignes adjacentes. Résumer les sorties déjà lues au lieu de les recopier.
3. Pour une exigence, ouvrir la section utile du [sujet](../sujet.md), du [cahier des charges](../cahier_des_charges.md) ou du [plan des phases](../plan_phases.md). Consulter le PDF d’origine si la formulation transcrite laisse un doute ou si une figure compte. Vérifier [les décisions](../decisions.md) et [questions ouvertes](../questions_ouvertes.md) quand un arbitrage est en jeu.
4. Pour une tâche longue, conserver le résultat attendu, les décisions confirmées, les fichiers modifiés, les vérifications et la prochaine action. Après une reprise, relire seulement les éléments qui peuvent avoir changé ou qui manquent pour poursuivre.

Exemple PowerShell depuis `maintidoc/` pour borner une recherche aux appels métier et à leurs tests.

```powershell
rg -n -m 6 'validate_output|model_call' core/workflow services/inference tests -g '*.py' -g '!**/__pycache__/**'
```

Pour évaluer un changement de consignes, rejouer les mêmes tâches représentatives depuis des sessions neuves, avec le même modèle et le même état de projet. Comparer la durée, les appels d’outils et, si le client les expose, les tokens d’entrée et de sortie. Vérifier aussi que le livrable remplit les critères et que les contrôles pertinents ont été exécutés.
