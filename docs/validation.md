# Validation de l’exploration

## Mesures locales

Démarrer la base de développement avec le jeu d’exemple, puis lancer depuis la
racine :

```sh
bun run supabase:start
uv run --package homepedia-api python scripts/validation/benchmark.py --runs 15
```

Le script exige une base locale sur l’adresse de bouclage, les douze communes
du jeu d’exemple et aucune publication. Il crée une publication et ses
observations dans une transaction annulée à la fin. Il mesure ensuite trois
volumes : 12, 1 000 et 5 000 communes, avec 20 observations par commune
(5 années, 2 types de logements, 2 types de ventes). Les valeurs et la
répartition spatiale sont synthétiques. Le volume maximal représente
100 000 observations. Cet essai ne mesure pas une publication nationale.

L’essai du 1er décembre 2026 a utilisé PostgreSQL 17 sur Supabase local,
Python 3.13, un AMD Ryzen 7 7800X3D avec 16 processeurs logiques et 29 Gio de
mémoire visible. Chaque scénario a une requête de chauffe, 15 mesures en série
et une requête séparée avec suivi des allocations Python. Le chronomètre
comprend le client ASGI, les requêtes PostgreSQL et la vérification des
réponses, y compris le décodage du CSV. Le temps CPU et le pic
d’allocations comprennent le client et l’API dans le même processus. Ils
excluent le processus PostgreSQL et ne représentent pas la mémoire RSS.
La taille est celle du corps de réponse sans compression. L’essai exclut la
latence réseau de l’hébergement, le navigateur et la vérification d’un jeton
Clerk par un service distant.

| Communes | Requête         |    Octets | Médiane (ms) | Max (ms) | CPU médian (ms) | Pic Python (Kio) |
| -------: | --------------- | --------: | -----------: | -------: | --------------: | ---------------: |
|       12 | Sélection triée |     1 153 |          1,5 |      1,7 |             1,2 |               65 |
|       12 | Comparaison     |     5 480 |          3,4 |      3,6 |             2,5 |               93 |
|       12 | Carte           |     8 631 |          4,8 |      5,2 |             3,6 |              119 |
|       12 | CSV complet     |    10 536 |          3,9 |      4,3 |             3,0 |              243 |
|    1 000 | Sélection triée |     3 852 |          1,8 |      2,0 |             1,2 |               70 |
|    1 000 | Comparaison     |     5 480 |          5,9 |      6,6 |             2,6 |               91 |
|    1 000 | Carte           |    45 756 |         10,3 |     10,6 |             5,6 |              392 |
|    1 000 | CSV complet     |   856 561 |         37,5 |     59,3 |            28,9 |            7 106 |
|    5 000 | Sélection triée |     3 905 |          3,6 |      4,2 |             1,4 |               70 |
|    5 000 | Comparaison     |     5 480 |         15,4 |     18,3 |             2,6 |               93 |
|    5 000 | Carte           |    45 944 |         21,1 |     28,5 |             5,8 |              392 |
|    5 000 | CSV complet     | 4 288 550 |        183,0 |    216,1 |           144,4 |           36 030 |

La sélection filtre une région, trie par population et demande jusqu’à
20 lignes à partir du milieu de la sélection. La comparaison charge les
quatre mêmes communes pour 2025. La carte combine une page de 100
centroïdes au maximum et les observations de ces mêmes codes. Les deux
réponses conservent le même millésime géographique. Le CSV reprend toutes
les communes filtrées. Le script contrôle leur nombre, la version de source et
l’égalité du prix de Lyon avec la comparaison. Le CSV de comparaison
conserve aussi l’ordre et les prix des quatre communes. À 5 001 communes, l’API
refuse le CSV avec le statut 413.

Ces mesures permettent de garder la pagination à 100 résultats et un export
synchrone limité à 5 000 communes avec un délai de 10 secondes. À 5 000 lignes,
la taille et les allocations Python sont environ cinq fois celles de 1 000
lignes. Un même export par plusieurs clients peut donc consommer sensiblement
plus de mémoire. La limite de délai couvre l’attente asynchrone du service
d’export. Le coût mensuel et les objectifs en hébergement restent à établir
avec la publication nationale, plusieurs requêtes concurrentes et les
informations de facturation. L’essai n’a pas comparé d’index SQL ni justifié
l’ajout d’un index. La croissance du temps de comparaison et de carte à
taille de réponse stable donne un scénario à examiner avec les plans
d’exécution sur des données nationales. Le suivi se poursuit dans
[LEM-38](https://linear.app/lemauvaiscoin/issue/LEM-38).

## Recette fonctionnelle

Prendre le jeu local de douze communes et une publication de test. Lancer
les tests avec `bun run test:integration`. Les cas avec des prix utilisent
une publication synthétique annulée après la requête. À défaut de publication,
l’interface doit afficher les communes et signaler l’absence d’observations.
Pour un essai d’identité complet, prévoir deux comptes Clerk de test et un
compte muni du rôle Homepedia `admin`. Conserver les codes, filtres, année
et identifiant de publication identiques dans les quatre surfaces.

| Parcours                         | Étapes et résultat attendu                                                                                                                                                                                                                                                                                   | Vérification locale                                                                                                                                                                                                                                 |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Visiteur, recherche et carte     | Chercher `01` dans la région `84`, retrouver Bourg-en-Bresse (`01053`). Retirer la recherche, trier par population et changer de page. Le total reste 12 et Lyon apparaît en tête. Les points et les observations correspondent aux codes et au millésime de la page.                                        | Tri, pagination, historique, sélection carte/table et affichage mobile vérifiés dans Chromium.                                                                                                                                                      |
| Visiteur, comparaison et sources | Choisir Lyon (`69123`) et Bourg-en-Bresse, puis ouvrir les sources. Vérifier année commune, unités, méthode et version DVF. Avec le jeu de tests, ajouter Grenoble dont le prix n’existe qu’en 2024. En 2025, son observation reste absente. Les médianes de Bourg-en-Bresse sont masquées pour deux ventes. | API vérifiée, y compris l’ordre des codes, les faibles effectifs et les réponses structurées pour un code inconnu ou répété.                                                                                                                        |
| Visiteur, accès privé            | Appeler la sauvegarde et l’export hors session. Avec Clerk configuré, le serveur répond 401.                                                                                                                                                                                                                 | Refus des routes privées et de l’export vérifié dans les tests HTTP avec des jetons de test locaux.                                                                                                                                                 |
| Utilisateur                      | Enregistrer une sélection, la retrouver après rechargement, puis la supprimer. Un second compte reçoit 404 en demandant cette sélection. Exporter la comparaison ou la sélection complète. Comparer les lignes du CSV aux résultats API, y compris les cellules vides et la provenance.                      | Cycle et isolation des sauvegardes testés avec des jetons signés localement. Export vérifié avec un jeton de test signé. La mesure de 12 à 5 000 communes injecte une identité de test. Connexion Clerk réelle à vérifier dans la recette intégrée. |
| Administrateur                   | Vérifier qu’un utilisateur avec un rôle d’organisation seul reste refusé. Avec le rôle Homepedia signé, ouvrir l’administration et contrôler la visibilité des tâches.                                                                                                                                       | Refus et accès vérifiés avec des jetons signés localement. Le tableau de bord a suivi la file et une relance avec le service de collecte arrêté.                                                                                                    |
| MCP                              | Avec un client MCP, ouvrir une session distante, découvrir les outils, puis demander le catalogue et la même comparaison. Contrôler les versions, prix, effectifs et absences face à l’API et au CSV. Tester aussi le refus d’un appel sans jeton valide.                                                    | Découverte OAuth, portée et parité API/MCP vérifiées localement avec le SDK officiel. Le contrôle hébergé attend la configuration de l’émetteur.                                                                                                    |

La restauration après panne relève de
[LEM-47](https://linear.app/lemauvaiscoin/issue/LEM-47). Le suivi de la recette
intégrée est dans [LEM-42](https://linear.app/lemauvaiscoin/issue/LEM-42).

### Parcours des sauvegardes dans le navigateur

L’essai local avec Chromium a utilisé un double du SDK Clerk côté navigateur.
FastAPI a vérifié de vrais jetons de session signés avec une clé de test
éphémère. Le parcours confirme la création, la restauration et la suppression
d'une recherche ou d'une comparaison, ainsi que l'isolation du cache au
changement de compte et à la déconnexion. Un jeton expiré provoque un refus
de l’API et un message de reconnexion. La connexion à une instance Clerk
reste à vérifier.

Dans une base PostgreSQL isolée, la comparaison 2025 d’Annecy (`74010`) et de
Bourg-en-Bresse (`01053`) a été sauvegardée avec un prix fictif de 3 600 €/m²
à Annecy. Après remplacement de cette publication, la restauration a repris
les communes et l’année sauvegardées et affiché 5 100 €/m² et 2 700 €/m².
Le CSV téléchargé confirme les mêmes valeurs, la même année, la nouvelle
publication et l’ordre des communes. Le CSV de recherche filtré sur Lyon
contenait uniquement la commune `69123`. Le test d’intégration couvre aussi
le remplacement de la publication, la restauration et l’égalité des prix
dans les deux réponses API.

Le client Python officiel MCP a appelé `compare_communes` avec les mêmes
codes et l’année 2025 dans cette base isolée. Sa réponse structurée était
identique à la réponse HTTP de `/v1/comparison`, y compris les prix de
5 100 et 2 700 €/m² et l’identifiant de publication 2. Le test utilisait le
transport HTTP du SDK et un émetteur de jetons local de test.

### Parcours de l’administration dans le navigateur

Avec le même double du SDK Clerk et de vrais jetons de test signés, le
navigateur a ouvert le tableau de bord pour le compte administrateur. Les
requêtes hors session ont reçu 401 et celles du compte sans rôle ont reçu 403. Un changement de compte ou une déconnexion a fermé le tableau de bord.

Le service de collecte est resté arrêté. La demande DVF a rejoint la file
PostgreSQL et l’interface a reçu son état par le flux SSE. Une tentative
déclarée en échec dans la base de test a pu être relancée. La nouvelle
tentative est restée en attente et une autre demande pour la même source
a reçu 409.
La publication de ventes en cours est restée visible. Sans MongoDB, le
tableau de bord a signalé l’indisponibilité des manifestes et des rejets.
Des réponses simulées ont aussi vérifié l’affichage d’un manifeste, de sa
provenance et d’un rejet. Aucune collecte externe n’a été exécutée.
