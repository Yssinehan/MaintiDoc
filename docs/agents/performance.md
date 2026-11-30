# Tokens et performance de MaintiDoc

## Où intervenir

- [Recherche](../../core/retrieval/search.py) pour les candidats texte et image, la fusion RRF, le reclassement et le nombre de preuves retenues.
- [Graphe](../../core/workflow/graph.py) pour les extraits, les images sélectionnées, les appels successifs et la validation des citations. [État du workflow](../../core/workflow/state.py) pour les réservations et le délai restant.
- [Inférence](../../services/inference/app.py) pour le gabarit multimodal et les plafonds de génération. Le chemin modèle vérifie actuellement une limite d’entrée de 8 192 tokens et utilise `max_new_tokens=850`. Mesurer avec le processeur du modèle après application du gabarit, images comprises. Vérifier ces valeurs dans le code avant de les utiliser comme référence.

## Réduire le coût par requête

1. Identifier le poste dominant sur les traces de référence. Mesurer l’attente du service, la recherche, le reclassement, la préparation du contexte et chaque appel génératif. Séparer les essais à froid et à chaud.
2. Ajuster un levier à la fois. Dédupliquer les preuves redondantes et sélectionner les passages et figures utiles avant de constituer le prompt. Conserver l’identifiant, la version, la page et suffisamment de texte pour soutenir chaque affirmation. Inclure la demande courante et les seuls éléments d’historique nécessaires.
3. Compter les tokens du prompt complet, schéma et images compris, puis laisser la place au JSON généré dans la fenêtre réelle du modèle. Si une réduction menace une preuve ou rend la réponse incomplète, privilégier une précision ciblée ou une abstention conforme au contrat. Une correction JSON consomme un nouvel appel.
4. Réserver les ressources avant chaque appel et respecter les plafonds des requêtes. Les contrôles d’accès côté serveur s’appliquent à la recherche, à l’ouverture et aux outils. Pour un cache de résultats dépendants des droits, tenir compte des versions du corpus et des droits courants, puis revalider l’accès avant toute restitution.

## Comparer avant et après

Comparer le même lot et le même ordre de scénarios à matériel, révisions, versions de corpus et d’index, concurrence et état de chauffe comparables. Isoler le paramètre testé et déclarer la taille de l’échantillon.

| Axe | Mesures à conserver |
| --- | --- |
| Coût | Tokens d’entrée et de sortie par appel et par demande, appels génératifs et MCP, latences médiane et p95, mémoire maximale si mesurable |
| Recherche | Rappel et qualité de classement selon le [protocole](../../evaluation/README.md), avec les populations et dénominateurs |
| Réponse | Taux de JSON valide, citations soutenues et couverture des affirmations, exactitude et abstentions justifiées |
| Parcours métier | Respect des budgets, révocation des accès, absence de fuite intergroupe et de création sans approbation dans les scénarios testés |

Le [cahier des charges, §16](../cahier_des_charges.md#page-pdf-16) fixe 3 appels MCP, 6 appels génératifs et 60 secondes de traitement automatique par demande. Seule l’attente humaine est exclue. Le p95 inférieur à 30 secondes est une cible pour une question texte sur corpus déjà indexé, sans OCR à la volée ni attente humaine. Les fixtures valident le parcours. Mesurer les tokens et la latence du modèle avec le profil d’inférence réel et déclarer tout écart ou résultat indisponible. Enregistrer les métriques et révisions sans contenu privé ni secrets.
