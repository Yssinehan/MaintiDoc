# Décisions avant gel technique

Les valeurs R sont des propositions du cahier, pas des décisions confirmées. Les rôles ci-dessous sont des responsabilités proposées ; les personnes restent à désigner. Les choix H et dépendances associées sont tous ouverts.

| Décision (section) | Valeur choisie | Statut | Responsable |
|---|---|---|---|
| GPU / VRAM (§19 ; sujet 11) | À CONFIRMER ; cible du sujet : 24 Go, benchmark obligatoire | à confirmer | Encadrant et référent IA (à désigner) |
| RAM / SSD (§19) | À CONFIRMER ; R : 32–64 Go RAM et provision 50–100 Go SSD | à confirmer | Référent infrastructure (à désigner) |
| OS et architecture CPU (§19, 24) | À CONFIRMER ; R : Linux | à confirmer | Référent infrastructure (à désigner) |
| Python (§24) | À CONFIRMER | à confirmer | Référent application (à désigner) |
| CUDA / pilotes NVIDIA (§24) | À CONFIRMER | à confirmer | Référent IA (à désigner) |
| PyTorch / Transformers / quantification / backend (§7, 19, 24) | À CONFIRMER ; Transformers initial, vLLM conditionnel | à confirmer | Référent IA (à désigner) |
| Deux familles et modèles d’équipements (§3, 24) | À CONFIRMER ; proposition : pompes et compresseurs | à confirmer | Responsable corpus (à désigner) |
| VLM exact et révision (§7, 24) | À CONFIRMER ; candidat Qwen/Qwen2.5-VL-7B-Instruct | à confirmer | Référent IA (à désigner) |
| Embedding texte et révision (§7, 25) | À CONFIRMER ; candidat BAAI/bge-m3 | à confirmer | Référent IA (à désigner) |
| Encodeur texte CLIP et révision (§7) | À CONFIRMER ; candidat sentence-transformers/clip-ViT-B-32-multilingual-v1 | à confirmer | Référent IA (à désigner) |
| Encodeur image CLIP et révision compatible (§7, 9) | À CONFIRMER ; candidat famille ViT-B/32, dépôt exact absent | à confirmer | Référent IA (à désigner) |
| Reranker et révision (§7, 11) | À CONFIRMER ; candidat cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 | à confirmer | Référent IA (à désigner) |
| Licences modèles et logiciels (§7, 24, 25) | À CONFIRMER ; contrôler PyMuPDF, stockage objet et model cards ; AIStor exige une licence MinIO AIStor | à confirmer | Responsable licences (à désigner) |
| Corpus : droits, provenance et licences (§8) | À CONFIRMER ; 30 à 50 documents autorisés attendus | à confirmer | Responsable corpus (à désigner) |
| Conservation traces (§15) | À CONFIRMER ; R : 30 jours | à confirmer | Responsable données (à désigner) |
| Conservation uploads (§15) | À CONFIRMER ; R : 7 jours | à confirmer | Responsable données (à désigner) |
| Conservation corpus / tickets / sauvegardes / approbations (§15, 20) | À CONFIRMER ; purge et sauvegardes cohérentes | à confirmer | Responsable données (à désigner) |
| Limites uploads (§16) | À CONFIRMER ; R : 10 Mo/image, 50 Mo/PDF, 200 pages ; unité exacte à fixer | à confirmer | Responsable sécurité (à désigner) |
| Utilisateurs simultanés et file GPU (§3, 16) | À CONFIRMER ; R : une requête GPU active et file bornée | à confirmer | Référent infrastructure (à désigner) |
| Contexte / pixels / images / tokens / quotas / plafond GPU (§16, 19) | À CONFIRMER après mesure | à confirmer | Référent IA (à désigner) |
| Équipe / responsables nominatifs / calendrier / soutenance (§3, 21, 24) | À CONFIRMER ; six semaines sous conditions | à confirmer | Porteur du projet (à désigner) |
| Hébergement / coût / TLS / sauvegarde / réseau (§19, 20, 24) | À CONFIRMER | à confirmer | Référent infrastructure (à désigner) |
| Images OCI exactes pour les neuf services (§20, 24) | PostgreSQL et Qdrant : digests CPU testés ; AIStor : digest officiel Quay vérifié et contrat Compose aligné, mais service unhealthy après rejet du fichier de licence ; autres images à confirmer | partiellement vérifié | Référent infrastructure (à désigner) |
| Transport MCP / auth / session / TTL approbation (§13, 16) | À CONFIRMER ; pas d’API de transport inventée | à confirmer | Responsable sécurité (à désigner) |
| Canonicalisation hash et transport idempotency_key (§13) | À CONFIRMER ; lier les quatre champs du §13 | à confirmer | Responsable sécurité (à désigner) |
| Dépendances Python et lock (§7, 24) | À CONFIRMER après test bout en bout | à confirmer | Référent application (à désigner) |
| Partition / annotation / arbitre / calendrier corpus (§11, 17) | À CONFIRMER ; R : 70/15/15 et 1 200 triplets | à confirmer | Responsable évaluation (à désigner) |

Les plafonds 3 MCP / 6 modèle / 60 s sont confirmés par les sources et par la demande, sans dérogation. La stack est demandée ; ses versions ne sont pas confirmées.

## Suivi CPU du 9 novembre 2026

Voir [phase_1_cpu.md](phase_1_cpu.md). PostgreSQL et Qdrant ont été démarrés avec leurs digests candidats ; authentification et persistance après redémarrage ont été vérifiées. AIStor est épinglé par digest et son contrat Compose suit la documentation officielle, mais le serveur a rejeté le fichier de licence local et reste unhealthy. Les sauvegardes, rétention, chiffrement et GPU restent à confirmer.
