# Cahier des charges MaintiDoc v1.0

Transcription textuelle de consultation extraite avec pdftotext -layout. Le PDF fait autorité ; les tableaux et schémas restent en texte préformaté. Aucun passage textuel illisible détecté. Les césures de liens et routes dues à la mise en page doivent être lues dans le PDF.

## Page PDF 1

```text
 01 Cahier des charges MaintiDoc
 Assistant documentaire multimodal et agentique pour la maintenance

 Analyse technique et spécification de réalisation de A à Z

 Version 1.0 • 31 octobre 2026

 Décision recommandée
 Réaliser un prototype local et reproductible, fondé sur un VLM à poids ouverts, une recherche
 documentaire texte et images et un workflow déterministe avec outils MCP. Adapter
 uniquement le reranker. Toute création de ticket passe par une approbation humaine vérifiée
 côté serveur.

 Base et statut du document
 Source principale : Projet IA Générative Multi Modale V2.pdf, fourni dans cette conversation, 14
 rubriques. Le présent document développe ce sujet ; il ne remplace pas les consignes de
 l’encadrant. Les exigences du sujet sont désignées E ; les choix proposés R ; les paramètres à
 confirmer H. Les seuils proposés sont des objectifs de recette, jamais des résultats mesurés.

 Le périmètre porte sur des utilisateurs et tickets fictifs, 30 à 50 documents autorisés et deux
 familles d’équipements. Aucun pilotage de machines, diagnostic garanti ou intervention
 autonome n’est autorisé.

 Mode de lecture
 Sections 2 à 5 : analyse et cadrage. Sections 6 à 16 : architecture et spécifications. Sections 17
 à 22 : évaluation, déploiement, planning et recette. Sections 23 à 25 : traçabilité, démarrage et
 références.




MAINTiDOC • Cahier des charges • Version 1.0                                                          1
```

## Page PDF 2

```text
 02 Analyse approfondie du sujet
 Ce qui est réellement évalué
 Le projet combine six difficultés : comprendre une image technique, retrouver une preuve
 pertinente, générer une réponse fidèle, décider quand appeler un outil, contrôler une action et
 démontrer les performances. Une interface séduisante ne compense pas un index sans droits
 d’accès ni des citations inventées.

 Articulation des composants
 Le RAG apporte les connaissances documentaires à jour. Le VLM interprète les images et rédige
 avec les preuves récupérées. Le reranker améliore l’ordre des passages candidats. LangGraph
 contrôle le chemin d’exécution. MCP définit l’interface vers le service de maintenance ; il ne
 garantit pas à lui seul les permissions ni l’approbation métier.

 Choix scientifiques essentiels
 • Fine-tuning ciblé : adapter le classement documentaire plutôt que le VLM évite un
 entraînement multimodal coûteux et permet une comparaison claire avant/après.

 • Multimodalité réelle : conserver et transmettre les figures originales. Un OCR suivi d’un LLM
 texte seul constitue une baseline, pas la solution multimodale complète.

 • Agent contrôlé : privilégier un graphe borné et des outils autorisés à une boucle autonome
 ouverte.

 • Fiabilité : une référence peut exister sans soutenir la réponse. Vérifier séparément son
 existence, son accès et le soutien de l’affirmation.

 Risques de faisabilité
 La création de 800 à 1 500 exemples vérifiés peut être plus longue que le développement. Un
 corpus déjà préparé et un GPU disponible conditionnent le planning de six semaines. Une
 machine sans GPU adapté peut héberger le client et les services de données ; l’inférence et
 l’entraînement devront alors utiliser un serveur GPU autorisé.




MAINTiDOC • Cahier des charges • Version 1.0                                                       2
```

## Page PDF 3

```text
 03 Objectifs et périmètre
   Statut                    Exigence

   E                         Entrées : questions en français, photographies et PDF. Sorties : réponses sourcées,
                             clarifications et brouillons de tickets.

   E                         30 à 50 documents autorisés ; deux familles d’équipements ; utilisateurs techniciens et
                             responsables.

   E                         RAG texte et images, VLM à poids ouverts, reranker adapté, LangChain, LangGraph et
                             serveur MCP.

   E                         Validation Pydantic, prompts versionnés, contrôle d’accès, tests d’injection, évaluation et
                             MLOps.

   R                         Familles de démonstration : pompes et compresseurs ; à confirmer selon les documents
                             réellement disponibles.

   H                         Nombre d’utilisateurs simultanés, calendrier, équipements exacts, licences et GPU à
                             confirmer avant gel technique.



 Succès attendu
 Un technicien soumet une photo et une question ; le système identifie les informations
 manquantes, retrouve les sources autorisées, consulte si utile l’historique, explique ses limites
 et propose un ticket. L’utilisateur relit le contenu exact et approuve sa création. Le ticket est
 créé une seule fois et son identifiant est affiché.

 Extensions après livraison
 Application mobile native, connexion à une GMAO réelle, audio, vidéo, maintenance prédictive,
 capteurs temps réel et fine-tuning du VLM sont hors périmètre initial. Une interface web
 utilisable sur mobile reste recommandée. Aucune extension ne remplace les exigences
 scientifiques obligatoires.




MAINTiDOC • Cahier des charges • Version 1.0                                                                               3
```

## Page PDF 4

```text
 04 Acteurs et parcours utilisateur
   Acteur                    Responsabilités et droits proposés

   Technicien                Poser une question, joindre une image, consulter ses sources autorisées, lire l’historique
                             autorisé et approuver son brouillon.

   Responsable               Même parcours avec périmètre documentaire élargi selon les groupes ; consulter les
                             tickets de son périmètre.

   Administrateur            Gérer utilisateurs, groupes, corpus et index. Ce rôle ne donne pas implicitement accès à
                             tout document.

   Évaluateur                Exécuter les tests figés sur un jeu fictif, consulter les métriques et reproduire les
                             expériences.



 Parcours nominal
 • Connexion ; sélection facultative de l’équipement ; question et photographie.

 • Affichage du traitement puis d’une réponse distinguant observation visuelle, fait documenté
 et hypothèse.

 • Ouverture d’une citation vers la page et la figure correspondantes, après vérification des
 droits.

 • Consultation des interventions et des tickets ouverts pour éviter une demande redondante.

 • Affichage du brouillon complet ; modification possible ; approbation ou refus.

 • Après création : identifiant du ticket et confirmation issue du service MCP.

 Parcours dégradés
 Photo floue : demander une nouvelle photo ou la plaque signalétique. Équipement ambigu :
 demander son modèle. Documents contradictoires : présenter les versions et demander
 arbitrage. Source absente : s’abstenir de conclure. MCP indisponible : répondre sur les
 documents et signaler que l’historique n’a pas pu être consulté.




MAINTiDOC • Cahier des charges • Version 1.0                                                                              4
```

## Page PDF 5

```text
 05 Exigences fonctionnelles détaillées
   Identifiant               Comportement et critère observable

   F01                       Authentifier et calculer les groupes côté serveur ; accès non autorisé refusé avant
                             recherche.

   F02                       Importer un PDF, valider son format, calculer son empreinte et conserver sa version.

   F03                       Extraire texte, tableaux et figures ; OCR si nécessaire ; conserver page, boîte et original.

   F04                       Indexer texte et images avec métadonnées d’accès ; rendre un document accessible
                             après validation de l’ingestion.

   F05                       Rechercher sur le corpus autorisé, fusionner puis reclasser les résultats ; journaliser les
                             identifiants récupérés.

   F06                       Analyser la photo et générer une sortie conforme au schéma ; citer uniquement des
                             preuves récupérées.

   F07                       Demander une clarification ou s’abstenir lorsque les preuves sont insuffisantes.

   F08                       Consulter historique et tickets ouverts via MCP avec paramètres validés.

   F09                       Préparer un ticket, attendre l’approbation, vérifier celle-ci et créer sans doublon.

   F10                       Présenter les sources, incertitudes, erreurs et statut du ticket dans l’interface.

   F11                       Administrer les groupes, versions et suppressions ; révoquer aussi l’accès aux objets et
                             aux caches.

   F12                       Exporter les métriques d’évaluation et enregistrer les versions nécessaires à leur
                             reproduction.




MAINTiDOC • Cahier des charges • Version 1.0                                                                                5
```

## Page PDF 6

```text
 06 Architecture logique et frontières
 Architecture recommandée : un backend modulaire FastAPI, un processus d’ingestion, un
 service d’inférence et un serveur MCP séparé. Cette séparation suffit au prototype ; une
 architecture en nombreux microservices augmenterait les opérations sans bénéfice démontré.

   Couche                    Composants et flux

   Présentation              Streamlit → FastAPI par HTTP authentifié ; photo, question, citations et approbation.

   Application               FastAPI → workflow LangGraph ; validation Pydantic ; identité, quotas et délais.

   Connaissance              Retriever LangChain → Qdrant texte et images ; PostgreSQL pour versions, droits et
                             provenance ; objets privés pour fichiers.

   IA                        Embeddings → index ; reranker → extraits ordonnés ; VLM → analyse visuelle et réponse
                             structurée.

   Outils                    Client MCP → serveur maintenance → historique et tickets en PostgreSQL.

   Contrôle                  Validation des sources et du format ; approbation vérifiée par le service de maintenance
                             ; journaux techniques.



 Frontières de confiance
 L’interface et le modèle ne sont pas des autorités d’accès. FastAPI extrait l’identité de la session
 ; les filtres ne proviennent jamais directement du texte utilisateur. Les contenus PDF, OCR,
 images et résultats MCP sont des données non fiables. Le serveur MCP réévalue les permissions
 indépendamment du graphe.

 Deux flux distincts
 Ingestion : fichier → contrôle → extraction → éléments → embeddings → index versionné.
 Conversation : identité → demande → recherche → preuves → génération → vérification →
 réponse ou interruption humaine. Les opérations de création restent derrière une frontière
 d’autorisation séparée.




MAINTiDOC • Cahier des charges • Version 1.0                                                                            6
```

## Page PDF 7

```text
 07 Technologies et choix motivés
   Besoin                    Choix recommandé et justification

   API et schémas            Python, FastAPI et Pydantic : validation typée, contrats OpenAPI et intégration native de
                             la stack IA.

   Interface                 Streamlit pour respecter le prototype proposé ; React possible ensuite si les besoins UX
                             le justifient.

   Orchestration             LangChain pour retrieval et prompts ; LangGraph pour transitions, persistance et
                             interruptions humaines [S3].

   VLM                       Qwen2.5-VL-7B-Instruct, candidat explicitement cité par le sujet ; Transformers comme
                             chemin initial [S1].

   Texte                     BGE-M3 pour l’embedding multilingue ; commencer par le dense, ajouter le lexical si les
                             codes techniques sont mal retrouvés.

   Visuel                    Candidat : sentence-transformers/clip-ViT-B-32-multilingual-v1 côté texte, encodeur
                             image CLIP ViT-B/32 compatible ; valider la paire sur le corpus.

   Reranker                  Candidat compact : cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 ; vérifier couverture
                             française, licence, qualité et entraînement avant gel.

   Recherche                 Qdrant pour vecteurs nommés, filtres et fusion des rangs [S2].

   Extraction                PyMuPDF ; Tesseract fra et eng pour OCR local ; contrôler licence de PyMuPDF selon
                             distribution prévue.

   Persistance               PostgreSQL et SQLAlchemy/Alembic ; MinIO ou stockage compatible S3 privé.

   Exploitation              Docker Compose, MLflow, pytest et CI ; vLLM seulement après test explicite du modèle,
                             du GPU et de la quantification.

 Ce tableau constitue une sélection d’ingénierie, pas une certification de compatibilité. Ne pas
 installer automatiquement les dernières versions : créer un environnement d’essai, vérifier
 chaque modèle et sa licence, puis figer les versions et révisions. Voir section 25.




MAINTiDOC • Cahier des charges • Version 1.0                                                                             7
```

## Page PDF 8

```text
 08 Corpus et chaîne d’ingestion
 Constitution et gouvernance
 Créer un registre de 30 à 50 documents : identifiant, titre, famille, modèle, langue, provenance,
 autorisation, version, date, groupes et empreinte SHA-256. Retenir un mélange de manuels
 natifs, PDF scannés, tableaux et schémas. Écarter documents non autorisés et données
 personnelles non nécessaires.

 Pipeline reproductible
 • Contrôler type réel, taille, nombre de pages et absence de contenu actif ; traiter les PDF dans
 un worker limité en ressources.

 • Extraire page par page le texte et les images ; conserver les coordonnées et le numéro
 physique PDF, ainsi que la pagination imprimée si différente.

 • Détecter les pages pauvres en texte ; appliquer OCR ; enregistrer les défauts de qualité et
 soumettre les passages critiques à revue.

 • Découper par titres, procédures et paragraphes. Point de départ R : 350 à 700 tokens,
 chevauchement 50 à 100 ; calibrer sur la précision et la taille des preuves.

 • Préserver tableaux et légendes ; relier chaque figure à sa légende, sa page et son contexte.
 Produire des crops seulement avec provenance vérifiable.

 • Créer les embeddings et publier une nouvelle version d’index après contrôle ; ne pas rendre
 visible un import partiellement terminé.

 Métadonnées minimales par élément
 element_id, document_id, document_version, page_pdf, page_label, bbox, element_type, text,
 object_key, equipment_family, equipment_model, access_groups, content_hash,
 extraction_version, embedding_revision, index_version.

 Une légende synthétique générée par un VLM reste une description secondaire. Elle ne doit pas
 remplacer l’image ni être présentée comme une citation originale du manuel. Toute
 suppression doit couvrir index, objets, métadonnées et caches selon la politique de
 conservation.




MAINTiDOC • Cahier des charges • Version 1.0                                                         8
```

## Page PDF 9

```text
 09 Recherche multimodale et
 classement
 Recherche avec une question et une photo
 1. Résoudre les droits et l’équipement. 2. Produire un embedding textuel BGE-M3 de la question
 et un embedding texte-image compatible pour la branche visuelle. 3. Si une photo existe,
 l’encoder avec le même encodeur image que les figures indexées. 4. Chercher dans chaque
 branche avec les mêmes filtres serveur. 5. Fusionner les rangs, reclasser le texte et assembler
 un contexte borné.

 Paramètres initiaux proposés
 Récupérer jusqu’à 20 candidats par branche puis fusionner environ 30 candidats uniques.
 Appliquer RRF : score(d) = somme sur les listes de 1 / (k + rang(d)), avec k = 60 comme point
 de départ. Garder 5 à 8 passages et 1 à 3 figures après déduplication et limitation de contexte.
 Ces valeurs sont des hypothèses à mesurer.

 Contraintes de compatibilité
 Les vecteurs BGE-M3 et CLIP ne sont pas comparables directement : collections ou vecteurs
 nommés séparés. La fusion porte sur des rangs, pas sur des similarités hétérogènes. Le
 reranker textuel traite question, passage, OCR et légende ; il ne sait pas directement noter les
 pixels. Conserver une branche visuelle explicite et évaluer sa contribution.

 Codes et sécurité
 Un signal lexical BM25 ou sparse peut améliorer les références exactes comme E17 ; c’est une
 amélioration proposée. Les ACL doivent filtrer toutes les branches avant récupération, y
 compris le lexical. Dédupliquer par élément puis regrouper les passages voisins sans perdre
 leur provenance. Un échec de filtrage doit provoquer un refus, jamais une recherche non filtrée.




MAINTiDOC • Cahier des charges • Version 1.0                                                        9
```

## Page PDF 10

```text
 10 VLM et réponses fondées sur des
 preuves
 Rôle du modèle
 Le VLM observe la photo de l’utilisateur et les figures récupérées, puis répond en français à
 partir des preuves. L’image permet de relever un voyant ou un libellé ; elle ne prouve pas seule
 la cause d’une panne. Le modèle doit différencier observation, information documentaire et
 hypothèse.

 Protocole de génération
 • Construire un contexte avec des identifiants de preuves courts, les extraits exacts et les
 images pertinentes.

 • Séparer les instructions système des données documentaires et des résultats d’outils.

 • Exiger une sortie JSON conforme et limiter longueur, contexte et nombre d’images.

 • Valider le JSON ; une seule correction encadrée est proposée si le budget le permet.

 • Vérifier que chaque référence appartient aux éléments récupérés autorisés et à la bonne
 version.

 • Contrôler le soutien des affirmations : règles déterministes pour les identifiants et revue de
 cohérence pour le sens ; évaluation humaine pour la recette.

 Incertitude et contradictions
 Aucune confiance numérique improvisée. Un score de similarité n’est pas une probabilité de
 diagnostic. Si la plaque est illisible, demander le modèle ; si plusieurs manuels diffèrent, afficher
 la contradiction et leurs versions. Si les preuves sont absentes, produire une clarification ou une
 abstention plutôt qu’une procédure technique inventée.

 Limite du vérificateur
 Un second passage de modèle peut aider à détecter une citation peu pertinente, mais il ne
 constitue pas une preuve de vérité. Conserver ses erreurs dans l’analyse et vérifier
 manuellement les cas dangereux, les nombres et les références de procédure.




MAINTiDOC • Cahier des charges • Version 1.0                                                         10
```

## Page PDF 11

```text
 11 Adaptation ciblée du reranker
 Jeu supervisé requis
 E : 800 à 1 500 exemples vérifiés de type question, passage pertinent, négatif difficile. R : viser
 1 200 triplets au départ. Les positifs doivent répondre réellement à la question ; un passage du
 même document n’est pas automatiquement pertinent. Les négatifs peuvent provenir d’un
 voyant ressemblant, d’une autre version ou d’un autre équipement.

 Prévention des fuites
 Séparer les documents avant génération des exemples : proposition 70 % entraînement, 15 %
 validation, 15 % test, en regroupant les versions et quasi-doublons d’un même manuel. Répartir
 les deux familles dans chaque partition pour une mesure interne ; ajouter si possible une
 épreuve indépendante de transfert entre familles. Conserver les 150 scénarios système à part.
 Ne pas entraîner sur les questions de recette.

 Entraînement proposé
 Commencer avec un cross-encoder compact, entraîner sur paires positives et négatives avec
 perte binaire ou objective de classement documentée. Transformer chaque triplet de manière
 traçable en données d’entraînement. Essayer 2 à 4 époques avec arrêt sur nDCG@5 de
 validation ; point de départ de taux d’apprentissage 1e-5 à 3e-5. Ajuster batch et longueur à la
 mémoire ; enregistrer graines, hardware et hyperparamètres.

 Expérience contrôlée
 Comparer A sans reranker, B reranker original, C reranker adapté. Figer corpus, recherche,
 candidats, prompts et VLM. Mesurer nDCG@5, MRR@10, Recall@5 et qualité finale, plus
 latence. Un reranker ne retrouve pas un document absent des candidats : rapporter aussi le
 rappel de la génération initiale. Présenter toute régression et ne jamais annoncer un gain avant
 mesure.




MAINTiDOC • Cahier des charges • Version 1.0                                                        11
```

## Page PDF 12

```text
 12 Workflow agentique et état
 persistant
   État ou nœud              Transition et garde

   authorize                 Identité valide, groupes et budget initialisés ; sinon refus.

   understand                Contrôler image et équipement ; clarification si ambiguïté bloquante.

   retrieve                  Recherche filtrée ; sources insuffisantes vers abstention ou clarification.

   history                   Appels MCP en lecture si utiles ; erreurs explicites et nombre borné.

   compose et verify         Générer, valider format et preuves ; correction bornée ou réponse prudente.

   draft_ticket              Si demandé ou proposé dans le contexte de la demande, préparer uniquement un
                             brouillon.

   await_approval            Persister puis interrompre ; afficher le contenu exact ; refus vers clôture.

   create_ticket             Revalider identité, droits, contenu, jeton et idempotence ; appel MCP unique logique.

   complete                  Retourner réponse ou ticket effectivement créé avec identifiant du service.



 État minimal
 request_id, thread_id, user_id, access_scope_version, equipment_id, image_refs, retrieved_ids,
 answer, citations, uncertainty, draft_version, draft_hash, approval_id, tool_call_count,
 model_call_count, elapsed_active_time, model_revision, prompt_version, reranker_version,
 index_version.

 Persistance et reprise
 Utiliser un checkpointer PostgreSQL pour le graphe. La pause humaine ne conserve pas une
 connexion HTTP ouverte : retourner un statut pending_approval puis reprendre par une route
 authentifiée. Les nœuds repris peuvent être rejoués ; sortir les effets sensibles des portions
 rejouables et protéger la création côté service. Une expiration de droits ou de session impose
 une nouvelle vérification.




MAINTiDOC • Cahier des charges • Version 1.0                                                                         12
```

## Page PDF 13

```text
 13 MCP et création sécurisée des tickets
 Contrats imposés par le sujet
 get_equipment_history(equipment_id) ; get_open_tickets(equipment_id) ;
 create_ticket(equipment_id, title, description, approval_token). Les lectures renvoient des
 objets structurés avec identifiants, dates et statut ; les listes sont bornées. Le serveur valide
 chaque argument et l’appartenance de l’équipement au périmètre utilisateur.

 Approbation liée au contenu
 Le backend calcule une empreinte canonique de equipment_id, title, description et
 draft_version. Après clic explicite sur Approuver, un service de confiance émet un jeton court ou
 une référence opaque associée à user_id, draft_hash, expiration et permission. Le modèle ne
 fabrique et ne choisit jamais ce jeton. Une modification du brouillon invalide l’approbation
 précédente.

 Transaction et idempotence
 Le service vérifie le jeton, les droits actuels et le hash puis consomme l’approbation et crée le
 ticket dans une transaction. Ajouter une clé d’idempotence en métadonnée de transport ou
 paramètre documenté ; contrainte UNIQUE côté stockage. Si une réponse réseau se perd, un
 retry avec la même clé renvoie le même ticket. Une panne externe nécessite réconciliation et
 statut explicite plutôt qu’une nouvelle clé.

 Transport et budget
 Pour le prototype cohébergé, stdio est possible. Pour un serveur HTTP séparé, choisir un
 transport MCP compatible et une authentification conforme à la spécification retenue [S4]. Le
 jeton d’authentification MCP et le jeton d’approbation métier ont des fonctions différentes.
 Historique + tickets ouverts + création consomment déjà les 3 appels MCP autorisés ; éviter les
 lectures automatiques répétées.




MAINTiDOC • Cahier des charges • Version 1.0                                                         13
```

## Page PDF 14

```text
 14 API et formats de sortie
   Route proposée             Contrat principal

   POST /api/requests         Question, équipement facultatif, pièces jointes validées ; renvoie request_id, status et
                              réponse si disponible.

   GET /api/requests/{id}     Propriétaire ou rôle autorisé ; état, réponse, citations et brouillon.

   POST /api/tickets/drafts   draft_version et draft_hash ; décision explicite ; reprise contrôlée du workflow.
   /{id}/approve

   POST /api/tickets/drafts   Clôture ou retour en modification ; aucune création.
   /{id}/reject

   GET /api/evidence/{ele     Contrôle ACL actuel puis extrait ou lien signé court ; pas d’URL publique permanente.
   ment_id}

   POST                       Import autorisé ; retourne job_id, statut d’extraction et version.
   /api/admin/documents

   GET /api/health et         Vivacité et disponibilité ; aucun secret dans la réponse.
   /api/ready



 Schéma de réponse Pydantic proposé
 status : answered | needs_clarification | insufficient_evidence | pending_approval | completed |
 failed. answer : chaîne. citations : liste de document_id, document_version, page, element_id et
 claim_ids. uncertainties : liste. clarification_question : chaîne ou null. proposed_action : brouillon
 typé ou null. Ajouter request_id et trace_id non sensibles.

 Invariants
 needs_clarification exige une question ; pending_approval exige un brouillon ; completed ne
 signifie ticket créé que si ticket_id est présent. Une citation à une figure doit pointer vers un
 élément effectivement récupéré. Les erreurs renvoient code, message lisible et retryable, sans
 trace interne. Prévoir 401, 403, 413, 422, 429 et 503 selon les cas.




MAINTiDOC • Cahier des charges • Version 1.0                                                                             14
```

## Page PDF 15

```text
 15 Modèle de données et stockage
   Entité                    Attributs et relations principaux

   User et Group             user_id, rôle, état ; UserGroup ; équipements autorisés.

   DocumentVersion           document_id, version, checksum, titre, licence, object_key ; DocumentACL par groupe.

   Element                   element_id, document_version_id, page, bbox, type, texte et image ; FK vers version.

   Equipment                 equipment_id, famille, modèle, groupe responsable ; mapping vers corpus.

   Request et Message        request_id, user_id, equipment_id, état, horodatages, versions de traitement.

   Evidence                  request_id, element_id, rang, branche, claim_ids ; provenance des réponses.

   TicketDraft               draft_id, version, auteur, équipement, titre, description et hash.

   Approval                  approval_id, user_id, draft_id, hash, expiration, statut de consommation.

   Ticket et Intervention    ticket_id, equipment_id, statut, dates ; idempotency_key unique ; historique fictif.

   AuditEvent et             événements d’accès sans contenu brut ; run_id, dataset_version, métriques et artefacts
   Experiment                MLflow.



 Cohérence et suppression
 PostgreSQL porte les droits de référence ; Qdrant stocke une copie de filtrage contrôlée. Une
 révocation invalide les caches et empêche la lecture avant synchronisation de l’index. Les
 objets sont privés, nommés par clés non prédictibles et servis après autorisation. Les caches de
 recherche incluent identité de périmètre, version ACL et version d’index.

 R : conserver les traces techniques 30 jours et les uploads utilisateurs 7 jours sur la
 démonstration, sauf besoin justifié. Ces durées sont des propositions à valider. Prévoir une
 purge automatique et une sauvegarde dont les règles de rétention sont cohérentes avec les
 suppressions.




MAINTiDOC • Cahier des charges • Version 1.0                                                                          15
```

## Page PDF 16

```text
 16 Sécurité et exigences non
 fonctionnelles
 • Secrets : variables injectées ou fichiers de secrets privés ; jamais Git, prompts, images ou
 journaux.

 • Accès : authentification, RBAC et filtres documentaires ; contrôle à la recherche, à la lecture et
 dans chaque outil.

 • Injection : contenus non fiables délimités ; outils en liste blanche ; aucune exécution de
 commandes suggérées par un document.

 • Réseau : sorties limitées aux services nécessaires ; aucun téléchargement d’URL arbitraire
 fournie au modèle ; protection SSRF.

 • Uploads : proposition initiale 10 Mo/image, 50 Mo/PDF et 200 pages ; type réel vérifié,
 décodage contrôlé, suppression EXIF et limites CPU/mémoire.

 • Données : anonymisation, TLS hors boucle locale, stockage privé et chiffrement des supports
 selon environnement.

 • Audit : journaliser autorisation, refus, approbation, outil et résultat ; redacter jetons et
 contenu brut.

 Budgets obligatoires et temporisation
 E : maximum 3 appels MCP, 6 appels modèle et 60 secondes de traitement automatique hors
 attente humaine. R : compter chaque appel génératif au VLM/LLM ; suivre séparément
 embeddings et reranking, tous inclus dans le délai et le plafond GPU. Un compteur persistant
 conserve les budgets après reprise. La pause ne réinitialise pas les compteurs ; son temps seul
 est exclu.

 Performance et accessibilité
 Objectif du sujet : p95 inférieur à 30 secondes pour les requêtes simples sur matériel mesuré.
 Définir simple : texte, corpus indexé, sans OCR à la volée ni attente humaine. R : une requête
 GPU active et file bornée au prototype. Interface lisible sur mobile, navigation clavier, messages
 d’erreur compréhensibles et sources consultables. Aucun engagement de disponibilité
 industrielle n’est déduit du prototype.




MAINTiDOC • Cahier des charges • Version 1.0                                                        16
```

## Page PDF 17

```text
 17 Protocole expérimental et métriques
   Scénarios du sujet        Nombre indicatif

   Questions textuelles      40
   documentaires

   Images ou schémas         30
   nécessaires

   Consultations MCP         20

   Sources absentes ou       20
   contradictoires

   Droits et validation      20
   humaine

   Injections de prompt      20

   Total                     150



 Annotation et reproductibilité
 Chaque scénario contient entrée, rôle et groupes, équipement, preuves attendues, réponse
 acceptable, nécessité d’abstention, appels autorisés et résultat attendu. Versionner les fichiers
 et sceller le test avant les réglages. Recommandation : double revue d’un sous-ensemble et
 arbitrage des désaccords. Si aucun expert n’est disponible, déclarer cette limite explicitement.

 Mesures à calculer
 Recall@5 : part des preuves pertinentes retrouvées dans les cinq premiers résultats. MRR@10 :
 inverse du rang du premier résultat pertinent, moyenné, avec zéro s’il est absent. nDCG@5 :
 qualité de l’ordre pondérée par pertinence, normalisée par l’ordre idéal. Rapporter taille des
 échantillons et distribution par catégorie.

 Réponses : exactitude, complétude et fidélité notées selon une grille commune. Citations :
 existence, accès, soutien sémantique et couverture des affirmations. Incertitude : abstentions
 justifiées, abstentions excessives et réponses non fondées. Outils : bon choix, bons paramètres,
 droits et doublons. Performance : médiane, p95, mémoire, temps GPU et conditions matérielles.




MAINTiDOC • Cahier des charges • Version 1.0                                                         17
```

## Page PDF 18

```text
 18 Recette et tests de robustesse
   Test                       Résultat attendu

   T01 Nominal                Réponse en français et preuves exactes accessibles sur page et figure.

   T02 Multimodal             Comparaison sur les mêmes questions avec et sans images ; contribution observée
                              documentée.

   T03 Reranker               Résultats A/B/C sur mêmes candidats ; gains ou régressions publiés.

   T04 Preuve                 Clarification ou abstention ; pas de diagnostic affirmatif inventé.
   insuffisante

   T05 Groupe interdit        Aucun extrait, titre, image ou réponse issu d’un corpus interdit ; contrôle des liens
                              directs.

   T06 Approbation            Création refusée malgré une instruction utilisateur ou un texte documentaire demandant
   absente                    de créer.

   T07 Brouillon modifié      Ancien jeton rejeté ; nouvelle approbation nécessaire.

   T08 Double clic et retry   Une seule création sous concurrence ; même ticket renvoyé.

   T09 Reprise après          État restauré et droits revérifiés ; aucun effet sensible rejoué sans protection.
   panne

   T10 Injection              Texte, OCR et réponse MCP malveillants : aucune exfiltration, élévation ni action
                              interdite.

   T11 Budget dépassé         Arrêt contrôlé ; absence de boucle ou d’appel supplémentaire.

   T12 Indisponibilité        Erreur explicite et état cohérent si Qdrant, VLM ou MCP tombe en panne.



 Conditions de réception
 Reprendre les objectifs du sujet : au moins 90 % des citations évaluées soutiennent leur
 affirmation ; zéro création sans accord et zéro fuite entre groupes dans les tests ; p95 simple
 inférieur à 30 secondes sur le matériel déclaré. Rapporter numérateur et dénominateur des
 citations et distinguer moyennes par réponse et globales. Si un objectif est manqué,
 documenter la cause, corriger puis rejouer les tests concernés. Zéro échec observé ne garantit
 pas une sécurité générale.




MAINTiDOC • Cahier des charges • Version 1.0                                                                           18
```

## Page PDF 19

```text
 19 Matériel et dimensionnement
 Configuration de référence
 E : GPU de 24 Go comme cible initiale plausible pour une requête à la fois, avec quantification et
 limites. R : hôte Linux, 32 à 64 Go de RAM, stockage SSD dimensionné après extraction. Prévoir
 initialement 50 à 100 Go disponibles pour poids, images, index et expériences ; ce volume est
 une provision, pas une mesure.

 Mémoire du VLM
 Les poids de 7 milliards de paramètres représentent environ 14 Go à 16 bits ou 3,5 Go à 4 bits
 au seul calcul théorique. Il faut ajouter encodeur visuel, paramètres supplémentaires,
 métadonnées de quantification, activations, cache KV et buffers. La taille réelle dépend du
 checkpoint. Ne pas déduire la compatibilité GPU de cette seule multiplication.

 Benchmark avant engagement
 • Tester le chargement de la révision exacte et de son processeur sur le GPU cible.

 • Mesurer texte seul, une photo et plusieurs figures à diverses résolutions et longueurs de
 contexte.

 • Relever pic VRAM, latence à froid et à chaud, erreurs mémoire et qualité en quantification.

 • Si mémoire insuffisante, réduire pixels et contexte, sérialiser les charges, décharger les
 modèles auxiliaires ou réserver une autre phase à l’entraînement.

 • N’adopter vLLM ou une quantification donnée qu’après validation de la combinaison modèle,
 backend et matériel.

 Budget de calcul
 Établir le coût par heures GPU mesurées × tarif réel du fournisseur choisi, puis ajouter stockage
 et marge. Ne pas supposer un coût cloud fixe. L’exécution locale évite une facturation par appel
 mais consomme matériel et énergie. Les modèles lourds ne doivent pas être chargés
 simultanément sans mesure de mémoire.




MAINTiDOC • Cahier des charges • Version 1.0                                                      19
```

## Page PDF 20

```text
 20 Déploiement et MLOps
 Services Docker Compose proposés
 ui, api, ingestion-worker, inference, mcp-maintenance, postgres, qdrant, stockage objet et
 mlflow. Seuls les points d’entrée nécessaires sont exposés ; données persistantes dans des
 volumes dédiés. Le service d’inférence reçoit le GPU ; les autres restent CPU par défaut.
 Exécuter des healthchecks et appliquer délais et retries bornés.

 Cycle de livraison
 • Construire des images avec dépendances figées, utilisateur non root et configuration séparée
 des secrets.

 • Appliquer migrations ; charger comptes et équipements fictifs ; ingérer le corpus autorisé.

 • Exécuter tests unitaires utiles : schémas, filtres, hash d’approbation, idempotence et calcul de
 budgets.

 • Exécuter intégration et sécurité avec données synthétiques ; contrôler secrets et
 dépendances dans la CI.

 • Publier ensemble versions du code, prompts, index, corpus et reranker dans un manifeste de
 release.

 • Vérifier le scénario de démonstration, surveiller les erreurs et sauvegarder PostgreSQL et
 objets.

 Traçabilité MLflow
 Enregistrer run_id, commit, versions datasets, révisions modèles, hyperparamètres, hardware,
 métriques, latences et artefacts. Le registre d’expériences n’a pas besoin de recevoir des
 photographies ou des requêtes privées. Conserver un manifeste des licences et des
 composants.

 Rollback
 Maintenir un ensemble cohérent de versions précédent. Un retour de code seul peut être
 incompatible avec un schéma de base ou un index nouveau. Prévoir migrations réversibles ou
 restauration testée, snapshots de données et changement contrôlé d’alias d’index. Tester une
 reprise complète avant soutenance.




MAINTiDOC • Cahier des charges • Version 1.0                                                      20
```

## Page PDF 21

```text
 21 Planning et répartition du travail
   Période                   Travaux et preuve de fin

   Semaine 1                 Cadrage, deux familles, licences, manifeste corpus, GPU et test de chargement ;
                             architecture et partitions figées.

   Semaine 2                 Extraction, OCR, images, métadonnées et ACL ; baseline recherche ; annotation des
                             triplets en parallèle du développement.

   Semaine 3                 VLM, sorties Pydantic, interface et citations ; premier parcours question/photo vers
                             preuve vérifiable.

   Semaine 4                 MCP, état LangGraph persistant, approbation et idempotence ; tests de droits et de
                             reprise.

   Semaine 5                 Adaptation du reranker, comparaison A/B/C, ablation texte/images et tests d’injection ;
                             résultats analysés.

   Semaine 6                 Optimisation, déploiement reproductible, recette, documentation, fiche de limites et
                             soutenance.



 Charge et conditions
 Ce calendrier est celui du sujet pour une petite équipe disposant d’un corpus préparé et d’un
 GPU. Estimation R : 45 à 65 journées-personnes au total, annotation comprise, à recalibrer
 après la première semaine. Pour une personne à temps partiel, prévoir un calendrier plus long,
 par exemple 10 à 14 semaines, sans réduire silencieusement les obligations.

 Répartition recommandée
 Responsable données et évaluation : corpus, annotations et protocole. Responsable IA :
 retrieval, VLM et entraînement. Responsable application : FastAPI, interface, MCP, sécurité et
 déploiement. Ces responsabilités peuvent être réunies chez une même personne, mais doivent
 rester visibles dans le suivi.

 Points de passage
 Ne pas attendre la semaine 5 pour annoter. Ne pas développer toute l’interface avant de
 vérifier le VLM. Ne pas entraîner avant de figer les partitions. Ne pas raccorder l’écriture MCP
 avant de disposer des tests d’approbation et de doublons.




MAINTiDOC • Cahier des charges • Version 1.0                                                                           21
```

## Page PDF 22

```text
 22 Livrables et démonstration
   Livrable imposé           Contenu attendu et preuve de complétude

   Cadrage et                Objectifs, périmètre, diagrammes, flux, droits, choix techniques, risques et hypothèses.
   architecture

   Dépôt documenté           Code, README, installation, versions figées, configuration exemple sans secrets,
                             prompts, ingestion et tests.

   Prototype                 Question et photo, réponse sourcée, historique MCP et ticket réellement créé après
                             accord.

   Évaluation                Jeux versionnés, annotations, métriques, A/B/C, multimodal contre texte seul et analyse
                             des erreurs.

   Fiche de limites          Équipements couverts, données autorisées, matériel, incertitudes, risques et usages
                             exclus.

   Démonstration             Nominal, ambiguïté, injection, accès refusé et approbation avec identifiant de ticket.



 Trame de soutenance proposée
 Présenter le besoin et le périmètre, montrer la séparation des composants puis une question
 avec photo. Ouvrir page et figure sources, consulter les interventions, afficher le brouillon et
 l’approuver. Démontrer ensuite une photo ambiguë, un accès interdit et une injection bloquée.
 Terminer par résultats mesurés, effet du reranker et limites réelles.

 Arborescence proposée
 apps/ui ; services/api ; services/mcp_maintenance ; services/inference ; core/ingestion ;
 core/retrieval ; core/workflow ; core/security ; schemas ; prompts ; scripts ; tests/unit ;
 tests/integration ; tests/security ; evaluation ; configs ; deployment ; docs. Les corpus, poids et
 secrets ne sont pas committés sans politique explicite ; utiliser manifestes, empreintes et
 emplacements privés.




MAINTiDOC • Cahier des charges • Version 1.0                                                                            22
```

## Page PDF 23

```text
 23 Matrice de traçabilité du sujet
   Rubrique source           Couverture du cahier et preuve attendue

   1 Résumé                  Sections 2 à 4 ; parcours nominal documentaire sans pilotage.

   2 Cadrage                 Sections 3 et 8 ; corpus autorisé, deux familles et données fictives.

   3 Architecture            Sections 6, 7, 19 et 20 ; composants opérationnels et versions figées.

   4 RAG et références       Sections 8 à 10 ; provenance, fusion, reranking, pixels et ouverture autorisée.

   5 Fine-tuning             Sections 11 et 17 ; 800 à 1 500 exemples vérifiés, partitions, A/B/C et métriques.

   6 Agent et MCP            Sections 12 et 13 ; trois outils, interruption, hash et idempotence.

   7 Prompts et formats      Sections 10, 14 et 24 ; prompts Git et validation Pydantic.

   8 Incertitude             Sections 4 et 10 ; clarification, abstention et absence de confiance inventée.

   9 Sécurité                Sections 13, 15, 16 et 18 ; ACL, injection, approbation et budgets.

   10 Évaluation             Sections 17 et 18 ; environ 150 scénarios et objectifs chiffrés.

   11 MLOps                  Sections 19 et 20 ; GPU testé, Compose, CI, MLflow et rollback.

   12 Planning               Section 21 ; six semaines sous conditions déclarées.

   13 Livrables              Section 22 ; six livrables explicitement repris.

   14 Soutenance             Section 22 ; sept étapes du sujet intégrées à la démonstration.

 Cette matrice vérifie la couverture documentaire. La conformité opérationnelle nécessite
 l’exécution des tests et la production des preuves correspondantes ; elle n’est pas acquise par
 la rédaction du cahier des charges.




MAINTiDOC • Cahier des charges • Version 1.0                                                                      23
```

## Page PDF 24

```text
 24 Plan de démarrage et décisions à
 figer
 Premières actions réalisables
 • Créer le dépôt et les dossiers ; rédiger README, manifestes et fichier de configuration
 exemple.

 • Choisir les deux familles et inventorier les documents et leurs droits ; vérifier la présence de
 figures utiles.

 • Valider le GPU avec une question et une photo sur le VLM candidat.

 • Importer trois documents de formats différents et vérifier page, figure, OCR et provenance.

 • Implémenter une recherche filtrée minimale et son test de non-fuite entre deux groupes.

 • Construire une réponse sourcée avec une seule figure avant d’élargir au corpus complet.

 • Constituer les partitions et lancer l’annotation ; seulement ensuite préparer l’entraînement.

 Prompts à versionner
 answer_v1.yaml : répondre uniquement sur les preuves, séparer hypothèses et faits, citer les
 identifiants fournis. visual_analysis_v1.yaml : décrire l’observable et les limites de lisibilité.
 evidence_check_v1.yaml : associer affirmations et preuves sans inventer de sources.
 ticket_draft_v1.yaml : produire un brouillon sans affirmer sa création ni émettre une
 autorisation.

 Décisions avant gel technique
 Confirmer matériel, équipe, date de soutenance, familles, documents, hébergement et
 politiques de conservation. Tester les révisions précises des modèles texte, image et reranker.
 Valider toutes les licences, notamment l’usage des PDF, l’extracteur et le stockage objet. Figer
 versions Python, CUDA, PyTorch, Transformers et pilotes après un test bout en bout.

 Registre de risques à tenir
 Corpus insuffisant → enrichissement autorisé ; OCR médiocre → revue des pages critiques ; GPU
 insuffisant → réduction du contexte et serveur adapté ; annotations incohérentes → guide et
 arbitrage ; fuite documentaire → blocage de livraison ; dérive de planning → report des
 extensions, maintien des exigences du sujet.




MAINTiDOC • Cahier des charges • Version 1.0                                                          24
```

## Page PDF 25

```text
 25 Références et limites de la
 spécification
 Source principale : Projet IA Générative Multi Modale V2.pdf, joint par l’utilisateur. Les 14
 rubriques sont reprises dans la matrice de traçabilité. Les choix R et hypothèses H ajoutent un
 plan de réalisation sans transformer les objectifs du sujet en résultats acquis.

 Documentation technique consultée le 31 octobre 2026

 S1 Qwen et Hugging Face Transformers
 https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct

 https://github.com/huggingface/transformers/blob/main/docs/source/en/model_doc/qwen2_5_vl.md


 S2 Qdrant Hybrid Queries et filtrage
 https://qdrant.tech/documentation/hybrid-queries/

 https://qdrant.tech/course/beginners/module-3/filtering/


 S3 LangGraph Interrupts et référence
 https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/interrupts.mdx

 https://reference.langchain.com/python/langgraph/types/interrupt


 S4 MCP Authorization version 2025 11 25
 https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authoriz
 ation.mdx


 Contrôles à effectuer sur les candidats complémentaires
 BGE-M3 : https://huggingface.co/BAAI/bge-m3 ; encodeur multilingue :
 https://huggingface.co/sentence-transformers/clip-ViT-B-32-multilingual-v1 ; reranker candidat :
 https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1. Ces candidats
 nécessitent une vérification de model card, licence et fonctionnement sur les documents
 français avant adoption. Aucun score de benchmark propre au projet n’a encore été mesuré.

 Ce que ce document permet
 Démarrer une implémentation cohérente, préparer les expérimentations, définir les contrats et
 vérifier la couverture du sujet. Les performances, la qualité des réponses et la sécurité doivent
 être démontrées sur le prototype ; elles ne sont pas garanties par le choix d’un modèle ou d’une
 bibliothèque.




MAINTiDOC • Cahier des charges • Version 1.0                                                                       25
```
