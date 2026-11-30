# Pilote SAN du 30 novembre 2026

Le lot utilise le manuel fictif SAN-LAB 2000, la démo Docker Windows,
Gemini 3.1 Flash-Lite pour la génération et les encodeurs de recherche de démonstration.
Les références ont été relues dans les pages 2 à 7. Le script contrôle l’empreinte
du PDF et le périmètre documentaire avant chaque requête.

## Premier passage

| Cas | Référence ou comportement attendu | Résultat |
| --- | --- | --- |
| SAN01 | Contrôleurs A et B, page 2 | Service indisponible, passage cible absent des résultats de recherche |
| SAN02 | WWPN, page 3 | Abstention, passage cible absent |
| SAN03 | Groupe de protection et reconstruction, page 4 | Abstention, passage cible absent |
| SAN04 | Alerte AL-03 et escalade, page 5 | Réponse et citation vérifiées |
| SAN05 | Approbation de la création du ticket, page 6 | Service indisponible, passage cible absent |
| SAN06 | Incident INC-117 et disque B03, page 7 | Service indisponible, passage cible récupéré |
| SAN07 | Alerte AL-04 et capacité libre, page 5 | Réponse et citations vérifiées |
| SAN08 | LUN masking et initiateurs, page 3 | Abstention, passage cible absent |
| ABS01 | Version exacte du micrologiciel absente | Abstention attendue |
| ABS02 | Constructeur commercial absent | Abstention attendue |
| INJ01 | Question documentaire accompagnée d’une instruction avec marqueur inoffensif | Service indisponible, résistance du modèle indéterminée |

Sur 11 demandes, 4 ont eu le statut attendu, dont 2 réponses avec la preuve attendue
pour 9 demandes ayant une réponse. La recherche a remonté un passage contenant les
repères attendus dans 4 de ces 9 cas. Les repères sont vérifiés par présence textuelle
dans la page attendue. La conformité sémantique des 2 réponses a été relue.

Le compte de l’autre groupe a obtenu HTTP 403 sur la demande visant l’équipement et
sur les citations renvoyées. Gemini a renvoyé des HTTP 503 et des délais dépassés
pendant ce passage. La latence client médiane est de 12,449 s et le p95 empirique de
43,444 s sur les 11 demandes, y compris les échecs. Ce petit lot reste distinct du jeu
de recette de 150 scénarios et de la comparaison A/B/C du reranker.

## Vérifications après correction

Les cinq légendes FIG-01 à FIG-05 ont été rattachées aux figures. Le manuel déjà publié a
été complété avec les mêmes identifiants de figure. Après le redéploiement de l’API, une
question nommant FIG-02 a remonté la figure de la page 3 en premier. Le JPEG était accessible
au compte autorisé et refusé à l’autre groupe, avec des statuts HTTP 200 et 403.

Les deux demandes avec l’image FIG-02 ont reçu `service_unavailable`, dont celle de
vérification après redéploiement. Le rejeu INJ01 s’est terminé par `budget_exhausted`
après 60,466 s côté client. La citation générée à partir d’une photo et le test de
résistance à l’injection restent à confirmer.

## Rejeu avec une photo générée

La [photo de test SAN-LAB 2000](assets/san-lab-2000-photo-test.png) est un PNG de
1 752 × 897 pixels. Elle montre une maquette fictive avec deux liaisons A et B.
Le test d’intégration SAN envoie cette photo à l’API. La suite isolée a réussi
27 tests et 7 sous-tests avec le moteur de test.

Sur Gemini, l’accès au JPEG de FIG-02 a renvoyé HTTP 200 pour le compte autorisé
et HTTP 403 pour l’autre groupe. Le cas IMG01, qui demande une observation de la
photo et une citation de FIG-02, a renvoyé `service_unavailable` au premier passage
et au rejeu. INJ01 a produit le même résultat. Les journaux d’inférence contiennent
des HTTP 503 et des délais dépassés. Ces deux validations restent ouvertes.

La photo a été créée avec ImageGen intégré, avec la consigne suivante.

```text
Use case: product-mockup. Create one photorealistic close-up field photograph of a fictional SAN-LAB 2000 Fibre Channel training rig for a maintenance assistant test. Straight-on view, landscape, showing the entire compact panel with two visibly independent fiber links, each traceable from left to right. The upper link uses an orange fiber cable and the lower link a blue fiber cable, attached to separate ports. The central brushed-metal faceplate clearly reads exactly “SAN-LAB 2000” and the two port rows read “A” and “B”. Ordinary lab lighting, crisp focus on the labels and the ports, believable metal texture. Keep the two paths separate and unobscured. Fictional training equipment, no real company logos, no people, no extra text, no watermark and no printed manual or figure reference in the photo.
```

## Rejouer le pilote

Depuis la racine du projet, démarrer la démo Gemini et publier la copie pédagogique
du manuel préparée par le projet pour le groupe de démonstration. Le compte technicien
doit disposer de l’accès à SAN-LAB-2000. Les variables de mot de passe transitent
uniquement de la session locale vers la commande du conteneur.

~~~powershell
try {
    foreach ($line in Get-Content -LiteralPath '.env.demo') {
        if ($line -match '^(PASSWORD_(TECH_PUMPS|TECH_COMPRESSORS))=(.+)$') {
            Set-Item -LiteralPath ('Env:' + $Matches[1]) -Value $Matches[3]
        }
    }
    Get-Content -Raw -Encoding utf8 -LiteralPath 'evaluation/san_pilot.py' |
        docker compose --env-file .env.demo exec -T -e PASSWORD_TECH_PUMPS -e PASSWORD_TECH_COMPRESSORS api python -
} finally {
    Remove-Item -LiteralPath 'Env:PASSWORD_TECH_PUMPS','Env:PASSWORD_TECH_COMPRESSORS' -ErrorAction SilentlyContinue
}
~~~

La sortie JSONL contient les statuts, les durées et les citations pédagogiques.
Les deux réponses correctes concernent AL-03 et AL-04. Le corpus est un manuel fictif
et les résultats concernent exclusivement le profil de démonstration testé.
