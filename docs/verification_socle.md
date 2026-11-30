# Vérification du socle préparatoire

Contrôles effectués le 2 novembre 2026, sans démarrer les services ni télécharger de modèles.

- Deux PDF copiés à l'identique (comparaison SHA-256) ; cahier 25 pages et sujet 10 pages,
  avec 25 sections et 14 rubriques respectivement. Extraction textuelle sans passage illisible détecté.
- Cinq tests unitaires Pydantic passent : clarification, brouillon requis, fin sans ticket implicite,
  erreurs publiques/champs inconnus et références structurées. Compilation Python réussie.
- 21 contrôles statiques passent : JSON/YAML/TOML, schéma réponse synchronisé, six catégories,
  conformité des exemples aux contraintes du schéma scénario via un validateur local ciblé,
  cohérence des identifiants du seed, registre vide, neuf services/healthchecks, GPU réservé,
  exposition loopback, variables déclarées/vides, dix phases et T01–T12, intégrité des PDF.
- Le validateur ciblé ne remplace pas une validation complète Draft 2020-12 par `jsonschema`
  après installation explicite des dépendances de développement. Cette vérification reste à faire.
- Docker, Ruff et pytest ne sont pas disponibles dans l'environnement de préparation :
  aucune validation Docker Compose par son moteur, aucun lint Ruff ni recette applicative revendiqués.
- Aucun test T01–T12 opérationnel exécuté : ils nécessitent l'application future et le corpus autorisé.
- Références OCI effectives non figées : valeurs obligatoires, sans défaut, bloquantes au lancement.
  Sondes non spécifiées volontairement en échec jusqu'à configuration confirmée.

Les versions d'outils présentes pendant la préparation ne constituent pas une décision de stack.
La conformité documentaire ne prouve ni la sécurité, ni la qualité, ni les performances du système futur.
