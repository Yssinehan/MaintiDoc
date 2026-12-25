# Client Telegram de démonstration

Ce client optionnel utilise l’API MaintiDoc en TLS avec un compte technicien dédié.
Il accepte, dans un seul chat privé autorisé, une question, une photo avec légende,
une précision ou la commande /historique suivie d’un identifiant d’équipement.
Les tickets se préparent et s’approuvent depuis l’interface web.

Utiliser un bot de démonstration dédié, un chat privé et un corpus fictif autorisé
à transiter par Telegram. Les questions, photos et réponses de ce canal transitent
par Telegram. Les identifiants MaintiDoc sont configurés côté déploiement.

Démarrage rapide : `scripts/start_telegram.ps1` demande le jeton en saisie masquée, trouve la conversation et
lance le client. L’option `-Stop` l’arrête. Les étapes manuelles suivent.

1. Créer le bot de démonstration avec BotFather et lui envoyer /start depuis le chat autorisé.
   Relever l’identifiant numérique du chat via getUpdates depuis une session privée,
   en prenant soin de garder le jeton hors des journaux et de l’historique de commandes.
2. Définir dans la session PowerShell les quatre variables suivantes, par un mécanisme de
   gestion de secrets ou via la lecture d’un fichier privé.

   | Variable | Valeur |
   | --- | --- |
   | TELEGRAM_BOT_TOKEN | Jeton du bot dédié |
   | TELEGRAM_CHAT_ID | Identifiant numérique du chat privé |
   | TELEGRAM_MAINTIDOC_USER | Identifiant du compte technicien de démonstration |
   | TELEGRAM_MAINTIDOC_PASSWORD | Mot de passe de ce compte |

3. Depuis la racine, avec la démo Docker démarrée, reconstruire l’image puis lancer le client
   dans un conteneur ponctuel. Le conteneur utilise le réseau et le certificat du profil UI.

   ~~~powershell
   docker compose --env-file .env.demo build ui
   docker compose --env-file .env.demo run --rm --no-deps -e TELEGRAM_BOT_TOKEN -e TELEGRAM_CHAT_ID -e TELEGRAM_MAINTIDOC_USER -e TELEGRAM_MAINTIDOC_PASSWORD ui python -m scripts.telegram_client
   ~~~

4. Envoyer une question sur un document de test, une photo fictive et /historique DEMO-P01.
   Si le bot demande une précision, reprendre la commande /preciser qu’il affiche.
   Vérifier qu’un autre compte Telegram ou un groupe n’obtient aucune réponse.

Le service effectue des requêtes sortantes vers Telegram. Utiliser une seule instance
de ce client pour le même bot, avec un bot configuré pour l’interrogation longue.

[Documentation Telegram Bot API](https://core.telegram.org/bots/api)
