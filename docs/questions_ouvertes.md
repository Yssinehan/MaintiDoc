# Questions ouvertes

Les PDF ont été extraits intégralement ; aucun passage textuel illisible détecté. Les liens et routes parfois coupés par la mise en page doivent être relus dans le PDF.

1. Quel GPU, quelle VRAM et quel benchmark de chargement réel ? Quelle RAM et quel SSD disponibles ?
2. Quel OS, quelle architecture, quelles versions Python, CUDA, pilotes, PyTorch et Transformers compatibles ?
3. Confirme-t-on pompes et compresseurs ? Quels modèles réels et quels documents autorisés (30 à 50) ?
4. Quelles révisions immuables du VLM, BGE-M3, CLIP texte, CLIP image et du reranker ? Quelle paire CLIP exacte ?
5. Quelles licences permettent corpus, modèles, PyMuPDF et stockage objet pour la distribution prévue ? AIStor est retenu comme candidat, mais a rejeté le fichier de licence local fourni ; obtenir une licence AIStor valide pour cette version ou approuver explicitement une autre distribution S3.
6. Quelles durées pour traces, uploads, corpus, tickets, approbations, caches et sauvegardes ? Qui valide la purge ?
7. Quelles limites d’upload, unités Mo/Mio, nombre de fichiers, pixels, pages et tokens ?
8. Combien d’utilisateurs simultanés, quelle taille de file, quels quotas et plafond GPU ?
9. Qui porte chaque responsabilité, quelle date de soutenance et quel calendrier réaliste ?
10. Quel hébergement GPU autorisé, quel coût mesuré et quelle politique réseau/TLS/sauvegardes ?
11. Quels digests OCI testés pour les neuf services ? PostgreSQL et Qdrant sont testés au runtime. AIStor est téléchargé et épinglé par digest, mais reste unhealthy après rejet de licence ; les cinq images applicatives et MLflow restent à confirmer. Aucune version n’est inventée.
12. Quel transport MCP séparé, quelle version du protocole, quelle authentification et quelle gestion de session ?
13. Quelle canonicalisation exacte du brouillon, quel TTL du jeton et quel emplacement documenté pour la clé d’idempotence ?
14. Quels identifiants de preuves et claim_ids pour les réponses ? Le cahier liste claim_ids mais ne définit pas leur syntaxe ni le balisage de answer ; le contrat garde des chaînes sans convention inventée.
15. Quel format produit final pour proposed_action et erreurs ? Les champs du brouillon reprennent §§12–15 ; les résultats de vérification visuelle et de soutien restent textuels dans l’enveloppe §14 en attendant un contrat spécialisé confirmé.
16. Quels documents serviront à chaque partition, qui annotera les 800–1 500 triplets et les 150 scénarios, qui arbitrera les désaccords ?
17. Quel healthcheck exact pour MinIO/MLflow et le transport MCP retenus ? Qdrant v1.16.0 est testé via `/readyz` avec Bash `/dev/tcp` et clé API. AIStor utilise `/minio/health/ready` documenté et `curl` présent ; la sonde répond 503 tant que le serveur rejette la licence. MLflow et MCP restent à définir.
18. Quelles versions de dépendances et quel lock après essai bout en bout ? Aucun Dockerfile, serveur ni migration métier n’est présent à cette étape.

## Arbitrages documentaires explicites

- Images figées demandées, références absentes : références OCI obligatoires et sans défaut, à fournir par digest après essai. Le gel effectif est donc en attente.
- Aucun composant métier implémenté : les services applicatifs et sondes non définies restent dans le profil `application`, avec healthchecks volontairement bloquants à configurer.
- Les six exemples d’évaluation sont des fixtures synthétiques ; ils ne sont ni des preuves réelles ni les 150 scénarios de recette.
- Les noms, identifiants et historiques du seed sont inventés uniquement au titre de la démonstration fictive explicitement demandée ; ils ne désignent aucun modèle industriel validé.

## Suivi CPU du 9 novembre 2026

Voir [phase_1_cpu.md](phase_1_cpu.md). PostgreSQL et Qdrant sont validés partiellement au runtime. AIStor est téléchargé et son contrat Compose est aligné, mais il reste unhealthy car le fichier de licence fourni a été rejeté. Uploads, rétention, sauvegardes et chiffrement restent À CONFIRMER.
