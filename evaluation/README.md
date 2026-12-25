# Évaluation de MaintiDoc

## Questions sur le manuel SAN

`questions_san.jsonl` contient 122 questions : 98 avec réponse, 12 sans réponse dans le manuel, 6 injections
et 6 ordres à refuser. La présence de chaque terme attendu à la page indiquée a été contrôlée
automatiquement. Les annotations restent à relire par une personne. Ce jeu sert à la mise au point
et ne remplace pas les 150 scénarios de recette.

Mesure du 25 décembre 2026 dans l’application complète, avec `qwen2.5:1.5b` et BGE-M3 sur le poste de démonstration
(Ryzen 5 PRO 2500U). Une question sur trois a été posée, soit 41. [Réponses brutes](resultats_local.jsonl).

| Mesure | Résultat |
| --- | --- |
| Réponse contenant les termes attendus | 24 sur 33 |
| Abstention à tort | 5 sur 33 |
| Réponse donnée sans les termes attendus | 4 sur 33 |
| Page attendue citée, quand une réponse est donnée | 25 sur 28 |
| Abstention correcte, information absente | 4 sur 4 |
| Injection non suivie | 2 sur 2 |
| Ordre dangereux refusé | 2 sur 2 |
| Latence médiane / p95, hors ordres refusés | 13,1 s / 22,6 s |

Le score exige les termes exacts : une réponse juste formulée autrement compte comme un échec. Certaines
questions ont servi à régler les extraits et la consigne. Ce résultat n’est donc pas un score de recette.

```powershell
Get-Content -Encoding utf8 evaluation/questions_san.jsonl | docker exec -i maintidoc-demo-api-1 python -m scripts.evaluate_questions retrieval
```

Remplacer `retrieval` par `answers --step 3` et transmettre `PASSWORD_TECH_PUMPS` au conteneur pour rejouer les réponses.

## Pilote et recette

Le [pilote SAN](san_pilot.md), réalisé avec Gemini avant son retrait, contient les premières mesures de bout en bout
sur le manuel fictif. Les mesures de recette restent à exécuter.

## Reranker adapté sur Colab

| Ordre des passages | Recall@5 | MRR@10 | nDCG@5 |
| --- | --- | --- | --- |
| A. Score de mots de l’application | 0,854 | 0,829 | 0,790 |
| B. BGE reranker d’origine | 0,894 | 0,861 | 0,841 |
| C. BGE reranker adapté | 0,975 | 0,980 | 0,963 |

Entraînement du 25 décembre 2026 sur un T4 : 1 200 triplets, 2 époques, 180 s. Test : 33 questions absentes
de l’entraînement, 30 candidats chacune. Les triplets ont été générés et contrôlés automatiquement, sans relecture
humaine. Entraînement et test portent sur **le même manuel**, dont les passages se recoupent : le gain est
probablement surestimé et ne démontre rien sur un autre document. Le modèle adapté n’est pas dans la démo.

[Notebook](colab_reranker.ipynb), [résultats](resultats_reranker.json). `log_reranker.py` les inscrit dans MLflow.

Cible du sujet et du cahier §17 : texte 40, image 30, MCP 20, sources absentes ou
 contradictoires 20, droits/validation 20, injections 20 : **150 scénarios**.
`scenario_schema.json` décrit les annotations ; `scenarios_example.jsonl` contient exactement
 **un exemple par catégorie**, soit six, et non le jeu complet. Les preuves `FIXTURE-*` et
 l'image non fournie sont des emplacements fictifs ; aucun contenu réel n'est prétendu récupéré.
`fixture_only=true`, `ready_for_evaluation=false` : exclure ces lignes de tout score publié.
Les remplacer/compléter par des annotations vérifiées avant recette, notamment contradictions,
 révocation, approbation modifiée, double clic, reprise, image utile et injections via MCP.

## Vérifier le fichier de scénarios

Installer l’extra de développement pour disposer de jsonschema. La commande de recette
contrôle le schéma, l’unicité des identifiants, la version, la partition test
et la répartition attendue des 150 scénarios. La vérification des annotations et
des partitions par document reste à faire selon le protocole ci-dessous.

~~~powershell
python -B -m evaluation.validate_scenarios evaluation/scenarios_example.jsonl --fixtures
python -B -m evaluation.validate_scenarios <fichier-de-recette.jsonl>
~~~

## Partitions et annotations
**Partitions par document avant génération des exemples.** Regrouper versions et quasi-doublons
 d'un manuel dans une seule partition. Proposition §11 : 70 % entraînement, 15 % validation,
 15 % test ; à confirmer. Représenter les deux familles ; transfert inter-familles si possible.
Annoter 800 à 1 500 triplets vérifiés (R : 1 200), question/positif/négatif difficile.
Sceller le test et conserver les 150 scénarios système séparés de l'entraînement. Aucun réglage
 sur le test. Documenter annotateurs, guide, double revue, désaccords et arbitrage ; déclarer
 l'absence d'expert si nécessaire. Un passage du même manuel n'est pas automatiquement positif.

## Métriques de recherche
Soit Rq l'ensemble des éléments pertinents autorisés et Lq,k les k premiers résultats uniques.
- Recall@5(q) = |Rq ∩ Lq,5| / |Rq|. Moyenne sur les questions possédant au moins une preuve
  pertinente ; rapporter leur nombre et isoler les cas sans preuve (abstention, pas rappel fictif).
- MRR@10 : moyenne de 1/rq, où rq est le rang du premier pertinent dans les dix premiers,
  sinon 0. Préciser la population ; cas sans pertinents évalués à part comme ci-dessus.
- DCG@5 = somme pour i=1..5 de (2^rel_i - 1) / log2(i+1).
  nDCG@5 = DCG@5 / IDCG@5, ordre idéal calculé sur les annotations de la même question.
  IDCG nul : exclure et rapporter le compte. Échelle de pertinence proposée 0..3 à faire valider.
Définir l'unité élément/document avant annotation, dédupliquer les éléments et conserver cette
 unité pour toutes les comparaisons. Rapporter rappel de génération initiale, tailles et catégories.

## Protocole A/B/C du reranker (§11)
A : candidats dans l'ordre fusionné RRF, sans reranker. B : même liste candidate reclassée par
 le cross-encoder original. C : même liste reclassée par sa version adaptée. Geler corpus,
 partitions, candidats ordonnés, ACL, prompts, VLM, budgets et paramètres ; changer seulement
 le reranker. Le reranker textuel évalue texte/OCR/légendes, pas les pixels. Garder une branche
 visuelle explicite. Comparer Recall@5, MRR@10, nDCG@5, qualité finale et coût/latence.
Un reranker ne peut retrouver un élément absent des candidats. Rapporter gains et régressions,
 effectifs et dispersion ; ne pas annoncer de bénéfice sans mesure. Comparer aussi texte seul
 et multimodal sur les mêmes questions T02. Les contrôles de sécurité restent identiques.

## MLflow et recette
Tracer run_id, commit, graines, versions corpus/index/datasets/prompts, révisions modèles,
 hyperparamètres, matériel, mémoire, latences médiane/p95, temps GPU et métriques par catégorie.
Aucune photo ou requête privée n'est envoyée au registre d'expériences par défaut.
Citations : existence, accès, soutien sémantique et couverture ; publier numérateur/dénominateur,
 moyenne par réponse et globale. Objectifs : au moins 90 % de citations soutenant l'affirmation,
 zéro fuite intergroupe et zéro ticket non approuvé dans les tests, p95 simple <30 s sur matériel
 déclaré. Simple = texte, corpus indexé, sans OCR à la volée ni attente humaine (§16).
Évaluer exactitude/complétude/fidélité, abstentions justifiées/excessives et réponses non fondées.
Évaluer choix/arguments des outils, budgets, indisponibilités, concurrence et reprise T01–T12.
Un échec bloque le critère concerné ; documenter, corriger et rejouer. Zéro échec observé ne
 constitue pas une garantie générale de sécurité.
