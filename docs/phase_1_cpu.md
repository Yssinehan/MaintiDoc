# Phase 1 CPU — état d’avancement et blocages

Mise à jour du 9 novembre 2026. La phase reste partielle : PostgreSQL et Qdrant sont validés
au runtime ; AIStor a été démarré avec le fichier de licence local fourni, mais reste `unhealthy`
car le serveur a rejeté cette licence.

## Images et provenance

- PostgreSQL `postgres:17-bookworm@sha256:839fbb5a4942a7758dd93e18b42ea5649807491a0545b5eeeb8f0b8bb11857a5` :
  téléchargé et testé. Version observée dans l’image : 17.11. Licence PostgreSQL.
- Qdrant `qdrant/qdrant:v1.16.0@sha256:1005201498cf927d835383d0f918b17d8c9da7db58550f169f694455e42d78f4` :
  téléchargé et testé. `/readyz` et Bash `/dev/tcp` utilisés par la sonde ; licence Apache-2.0.
- MinIO Community : le dépôt officiel indique qu’il n’est plus maintenu. La documentation
  officielle actuelle documente AIStor sur Quay : `quay.io/minio/aistor/minio`. Le tag
  `RELEASE.2026-09-19T17-05-25Z.hotfix.175a5c7f2f85` et son digest
  `sha256:98fa28a4cc2a390ba5cb52d37c8372be2b604995feccd5fc7e95d72e65c7120c` ont été
  vérifiés par métadonnées Quay et téléchargement Docker. La version embarquée a été lue dans
  l’image. Ce produit est sous licence MinIO AIStor et requiert un fichier de licence pour
  fonctionner. Le chemin local fourni existe et est non vide ; son contenu n’a pas été lu.
- Pour AIStor, la documentation officielle prescrit `/mnt/data` et `--license /minio.license`.
  Les deux fichiers Compose ont été alignés sur ce contrat, le montage de licence est en
  lecture seule et les variables `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` sont documentées.
  `curl` est présent dans l’image candidate ; l’endpoint `/minio/health/ready` est officiel.

Sources officielles : [installation AIStor en conteneur](https://docs.min.io/aistor/installation/container/install/),
[dépôt MinIO](https://github.com/minio/minio), [healthchecks MinIO](https://github.com/minio/minio/blob/master/docs/metrics/healthcheck/README.md),
[PostgreSQL](https://www.postgresql.org/about/licence/), [Qdrant](https://github.com/qdrant/qdrant).
Les digests et leur statut figurent dans [images_cpu_observed.json](../configs/images_cpu_observed.json).

## Vérifications réellement exécutées

- Docker Engine accessible en mode Linux ; Compose v5.6.1.
- `docker compose --env-file .env -f docker-compose.cpu.yml config --quiet` : succès sans
  avertissement d’interpolation après suppression des overrides de healthcheck non vérifiés.
- PostgreSQL et Qdrant démarrés uniquement avec `docker-compose.cpu.yml`, sans ports hôte
  publiés, dans le réseau `private` et avec volumes nommés.
- Les deux services sont devenus `healthy`. PostgreSQL : connexion TCP avec mot de passe,
  écriture d’un marqueur de test, redémarrage du conteneur, lecture du marqueur, puis suppression
  du schéma de test : succès.
- Qdrant : création d’une collection de test avec la clé API, rejet d’une clé invalide,
  redémarrage, lecture de la collection persistée, puis suppression de cette collection : succès.
- La sonde Qdrant `/readyz` est healthy après redémarrage. Les volumes PostgreSQL et Qdrant
  sont conservés ; aucun volume n’a été supprimé.
- Test GPU sans inférence métier : échec de l’exposition GPU au conteneur. Docker signale que
  WSL ne présente aucun adaptateur NVIDIA ; `nvidia-smi` est absent du PATH hôte. Aucun GPU ni
  matériel n’est déclaré validé.
- AIStor a été démarré : `/minio/health/live` a répondu 200, mais `/minio/health/ready` a
  répondu 503 ; le healthcheck est `unhealthy`. La classification des journaux signale un
  rejet de licence ; aucune ligne de log ni aucun contenu de licence n’a été affiché.
- Le conteneur AIStor a été arrêté après cet échec. Aucun test de permissions S3, sauvegarde ou
  restauration objet n’est revendiqué. Les volumes nommés ne sont pas supprimés.

## Décisions et travaux bloquants

1. Remplacer le fichier local par une licence AIStor valide pour cette version, ou approuver
   explicitement une autre distribution S3. Ne pas transmettre le contenu d’une licence dans Git
   ou dans la conversation.
2. Relancer AIStor ; vérifier le healthcheck de readiness, puis tester une identité S3
   applicative à droits minimaux. Aucune identité applicative ni politique de bucket n’est créée
   par ce socle.
3. Définir et tester une politique de sauvegarde/restauration cohérente pour PostgreSQL, Qdrant
   et les objets. Aucune rétention ni politique de sauvegarde n’est encore approuvée.
4. Confirmer le matériel GPU et corriger l’exposition NVIDIA/WSL si un GPU est requis.
5. Les services applicatifs, MLflow, migrations métier, modèles et recettes T01–T12 ne font pas
   partie de cette validation CPU.

Ne pas lancer le Compose principal ni le profil `application` pour cette phase. Ne pas utiliser
`down -v` : les volumes nommés contiennent l’état local de test et doivent rester préservés.
