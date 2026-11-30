# Checklist humaine

Toutes les cases sont ouvertes ; une description n'est pas une validation.

- [ ] Tester le GPU réel : révision exacte du modèle/processeur, texte, photo et figures ;
      pics VRAM, latence à froid/chaud et qualité après quantification. Valider RAM/SSD/OS/CUDA.
- [ ] Confirmer les deux familles, modèles couverts, équipe, responsables et soutenance.
- [ ] Constituer 30–50 documents utiles avec figures ; obtenir autorisation, provenance,
      licence, version et groupes ; alimenter le registre, anonymiser. Ne pas committer le corpus.
- [ ] Vérifier les licences des modèles et de tous les composants, notamment PyMuPDF et
      MinIO, selon la distribution prévue ; conserver les justificatifs, pas seulement un lien.
- [ ] Valider images par digest et dépendances après essai bout en bout ; remplir les décisions.
- [ ] Définir rétention/purge/sauvegardes, limites uploads et quotas ; valider les risques.
- [ ] Séparer documents/versions/quasi-doublons AVANT génération ; annoter 800–1 500 triplets
      et 150 scénarios (40/30/20/20/20/20), sceller le test, doubler la revue d'un sous-ensemble.
- [ ] Relire le code critique : ACL de toutes les branches, accès direct, révocation/cache,
      approbation liée au hash, expiration, idempotence transactionnelle et concurrence.
- [ ] Examiner aussi budgets atomiques/persistants, reprise, secrets, injections OCR/MCP et SSRF.
- [ ] Vérifier manuellement citations, nombres, procédures et cas dangereux ; distinguer les
      limites d'un vérificateur modèle et l'absence éventuelle d'expert.
- [ ] Exécuter T01–T12 et conserver preuves, effectifs et écarts ; zéro échec ne garantit pas tout.
- [ ] Tester restauration et rollback cohérent code/base/index/objets avant démonstration.
- [ ] Publier honnêtement résultats A/B/C, ablation multimodale, régressions, coûts et matériel,
      même sans amélioration ; aucun score, licence ou compatibilité inventé.
- [ ] Présenter l'aide documentaire et ses limites : aucun pilotage, diagnostic garanti ou action
      autonome ; seules les créations explicitement approuvées sont permises.
