# LEM-13 — Traitement distribué avec Databricks

Essai pour [LEM-13](https://linear.app/lemauvaiscoin/issue/LEM-13). Il exécute
un vrai traitement PySpark sur les ventes DVF dans l'espace Databricks Free
Edition du projet, compare sa sortie à un calcul indépendant, et cherche ce
qui prouve, ou non, une exécution sur plusieurs nœuds. Le sujet Epitech exige
« a cluster of machines » qui répartit le travail « across multiple nodes » :
c'est le risque principal. Le traitement et ses mesures servent de base à
l'extension nationale de [LEM-21](https://linear.app/lemauvaiscoin/issue/LEM-21).

Mesures des 27 et 30 novembre 2026, espace `dbc-664c524c-5353` (AWS
`us-east-2`), catalogue `workspace`.

## Reproduire

Deux fichiers versionnés :

| Fichier                                       | Rôle                                                                                                                                                                                |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `scripts/exploration/databricks_trial_job.py` | Job PySpark exécuté par Databricks : lecture CSV, transformation, écriture Parquet, relecture, sonde des workers et du réseau. Rapport JSON sur la sortie standard.                 |
| `scripts/exploration/databricks_trial.py`     | Script local `uv run` : télécharge DVF, l'envoie dans le volume, dépose le job, le soumet en serverless, lit l'historique des requêtes, rapatrie le Parquet et le compare à DuckDB. |

```sh
databricks auth login --profile homepedia   # une fois, jeton OAuth local
uv run scripts/exploration/databricks_trial.py s           # puis m, puis l
```

Paramètres :

- **Entrée** : [DVF géolocalisée](https://files.data.gouv.fr/geo-dvf/latest/csv/)
  d'Etalab, millésimes 2021 à 2025, fichiers publiés le 18 mai 2026. Copie
  locale dans `.cache/lem-13/dvf/` (ignorée par Git).
- **Paliers** : `s` = départements `15`, `2A`, `69`, `75` sur 5 ans (20
  fichiers) ; `m` = France entière 2025 en un seul `full.csv.gz` ; `l` = tous
  les fichiers départementaux sur 5 ans (485 fichiers, 514 Mo compressés).
- **Volume** : `/Volumes/workspace/lem_13/data/raw/<palier>/` en entrée,
  `/Volumes/workspace/lem_13/data/out/<palier>/` en sortie (schéma
  `workspace.lem_13`, volume géré `data`).
- **Calcul** : job ponctuel (`jobs submit`), tâche `spark_python_task`,
  environnement serverless version 3, 32 partitions pour la sonde.

## Traitement

Règles identiques dans `price_per_m2` (PySpark) et dans la requête `EXPECTED`
(DuckDB, écrite séparément) :

1. Toutes les colonnes lues comme texte : `code_commune` garde ses zéros et
   `2A`/`2B`.
2. Ventes seulement (`nature_mutation = 'Vente'`), valeur foncière positive.
3. Une mutation compte plusieurs lignes (lots, parcelles, natures de
   culture). Les logements (`code_type_local` 1 ou 2) sont dédoublonnés sur
   mutation, parcelle, premier lot, type et surface.
4. Mutation retenue si : un seul logement, une seule commune, aucun local
   commercial (`code_type_local` 4), surface bâtie positive.
5. Prix au m² = valeur foncière / surface bâtie, gardé entre 100 et
   50 000 €/m².
6. Sortie : nombre de ventes et médiane exacte (`percentile` en Spark,
   `quantile_cont` en DuckDB) par commune, année et type de logement.

Les dépendances vendues avec un logement restent dans la mutation : leur prix
est attribué au logement. C'est un choix de l'essai, à revoir dans LEM-19.

## Mesures

| Palier                 | Entrée                    | Lignes lues | Envoi vers le volume | Démarrage | Exécution | Bout en bout | Lignes en sortie | Écart avec DuckDB                          |
| ---------------------- | ------------------------- | ----------: | -------------------: | --------: | --------: | -----------: | ---------------: | ------------------------------------------ |
| `s` (1er passage, CLI) | 20 fichiers, 24,8 Mo gzip |   1 000 559 |                5,1 s |       4 s |      63 s |       ~ 74 s |            4 537 | non mesuré                                 |
| `s`                    | 20 fichiers, 24,8 Mo gzip |   1 000 559 |                4,4 s |       3 s |      38 s |         42 s |            4 537 | 0 ligne manquante, 0 écart, médiane ±1e-12 |
| `m`                    | 1 fichier, 98,3 Mo gzip   |   3 714 829 |               16,4 s |       2 s |      45 s |         48 s |           37 512 | 0 ligne manquante, 0 écart, médiane ±1e-12 |
| `l`                    | 485 fichiers, 538 Mo gzip |  20 382 915 |               22,3 s |       3 s |      95 s |         99 s |          190 101 | 0 ligne manquante, 0 écart, médiane ±4e-12 |

Détail par requête Spark (historique des requêtes, voir « Preuves ») :

| Palier   | Étape                      |  Durée | Temps cumulé des tâches | Rapport | Tâches |
| -------- | -------------------------- | -----: | ----------------------: | ------: | -----: |
| `s`      | Lecture et comptage        |  0,6 s |                   4,2 s |     7,5 |     19 |
| `s`      | Transformation et écriture |  3,1 s |                  10,6 s |     3,4 |     44 |
| `m`      | Lecture et comptage        |  3,6 s |                   3,6 s |     1,0 |      3 |
| `m`      | Transformation et écriture | 10,1 s |                  20,2 s |     2,0 |     34 |
| `l`      | Lecture et comptage        |  5,7 s |                  36,0 s |     6,3 |     17 |
| `l`      | Transformation et écriture | 24,8 s |                 148,8 s |     6,0 |     48 |
| `s`, `m` | Sonde (32 tâches de 2 s)   | 13,0 s |                 ~ 101 s |     7,8 |     32 |

Lectures :

- L'essentiel du temps d'un petit job est fixe : démarrage, sonde (13 s) et
  premier accès au volume (21 s au premier passage, 4 s ensuite). Multiplier
  l'entrée par 3,7 (`s` vers `m`) n'a ajouté que 7 s d'exécution. Aucun gain
  de vitesse n'est déduit de ces chiffres : la comparaison avec une seule
  machine n'a pas été faite, et DuckDB traite `m` en local en quelques
  secondes.
- Un `.csv.gz` n'est pas découpable : `full.csv.gz` est lu par une seule
  tâche (rapport 1,0). Pour LEM-21, lire les fichiers départementaux (une
  tâche par fichier) ou convertir une fois en Parquet.
- Volume vers poste local et inverse : environ 6 Mo/s par l'API Files.

## Mode de calcul et preuves d'exécution distribuée

Mode utilisé : **serverless jobs compute** de la Free Edition, le seul
disponible. Pas de cluster configurable, pas de Spark UI ni de journaux
Spark. Le job passe par Spark Connect : `sparkContext`, `rdd` et
`getNumPartitions()` sont indisponibles. Les clés `spark.executor.instances`,
`spark.databricks.workerNodeTypeId` et la version Spark sont refusées
(`AnalysisException`) ; `spark.sql.shuffle.partitions` vaut `auto`.

Ce qui est observable :

| Élément                                                                                    | Valeur                                                                                                                               | Ce que cela prouve                                                                                                                                                                                 |
| ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Historique des requêtes (`GET /api/2.0/sql/history/queries?include_metrics=true`), par job | Nombre de tâches planifiées et terminées, temps cumulé des tâches, lignes et octets lus                                              | Le travail est découpé en tâches qui s'exécutent en parallèle (temps cumulé jusqu'à 7,8 fois la durée).                                                                                            |
| Sonde `mapInPandas` sur 32 partitions                                                      | 8 bacs à sable distincts (`boot_id` et IP `192.168.210.34` à `.41` différents), 4 vagues de 8 tâches, 8 CPU et 1 Gio visibles chacun | 8 workers Python isolés en parallèle. Le noyau affiché (`4.4.0 #1 SMP Sun Jan 10 15:06:54 PST 2016`) est celui de gVisor : chaque UDF tourne dans un bac à sable, pas directement sur une machine. |
| Nom d'hôte, PID                                                                            | Vide, PID 1 partout                                                                                                                  | Rien : masqués par le bac à sable.                                                                                                                                                                 |
| `spark.databricks.clusterUsageTags.clusterId`                                              | `1127-155631-8m0gd9pl-v2n`, identique pour tous les runs du 27 novembre                                                              | Un même pool serverless sert les runs ; rien sur sa taille.                                                                                                                                        |
| `system.compute.node_timeline`, `system.compute.clusters`                                  | Accessibles, 0 ligne                                                                                                                 | Ces tables ne couvrent que le calcul classique.                                                                                                                                                    |
| `system.query.history`                                                                     | Aucune ligne pour les jobs au moment de la mesure                                                                                    | Rien.                                                                                                                                                                                              |

Conclusion : l'exécution **parallèle et répartie en tâches** est prouvée. Le
nombre de **nœuds physiques** ne l'est pas : 8 bacs à sable peuvent tenir sur
une seule machine de 8 cœurs comme sur plusieurs. La Free Edition ne permet
pas de vérifier plusieurs nœuds.

### Options pour prouver plusieurs nœuds

Rien de payant n'a été lancé. Coûts à confirmer avant tout lancement, par
exemple avec `system.billing.list_prices`.

| Option                                                          | Preuve obtenue                                                                      | Coût                                                                                 | Effort                                                                |
| --------------------------------------------------------------- | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| Spark standalone en Docker Compose : 1 maître, 2 ou 3 workers   | Spark UI : onglet Executors avec un hôte par worker, tâches réparties par exécuteur | 0 €                                                                                  | Faible : `databricks_trial_job.py` ne dépend que de PySpark et pandas |
| Même chose sur 2 ou 3 VM (campus, crédits étudiants)            | Plusieurs machines réelles, Spark UI                                                | 0 € si crédits ou machines de l'école                                                | Moyen : réseau entre VM                                               |
| Essai Databricks payant, cluster classique 1 driver + 2 workers | Spark UI, `system.compute.node_timeline`                                            | DBU « Jobs Compute » + instances EC2 ; quelques USD par heure de cluster, à chiffrer | Faible, mais compte et carte bancaire : décision humaine              |

Recommandation : garder Databricks Free Edition pour le pipeline, et fournir
la preuve multi-nœuds avec le même job sur Spark standalone en Docker (ou VM),
captures de la Spark UI à l'appui. Pas de dépense dans l'enveloppe de
50 USD/mois pour ce seul besoin.

## Échanges de données et R2

| Chemin                                                                  | Résultat                                                                                                                                                                                                                                                                                        |
| ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Poste local vers volume Unity Catalog (CLI `fs cp`, SDK `files.upload`) | Fonctionne : 24,8 Mo en 4,4 s, 98,3 Mo en 16,4 s.                                                                                                                                                                                                                                               |
| Volume vers poste local (SDK `files.download`)                          | Fonctionne : Parquet de sortie rapatrié pour la comparaison.                                                                                                                                                                                                                                    |
| Sortie internet depuis le serverless                                    | Ouverte : `files.data.gouv.fr` (302 vers le fichier), `pypi.org` (200), `example.com` (200), `s3.us-east-2.amazonaws.com` (405 sur `HEAD /`).                                                                                                                                                   |
| Client S3 depuis le serverless                                          | `boto3` 1.34.69 présent. `list_objects_v2` anonyme sur un bucket public AWS avec `endpoint_url` explicite : 3 objets listés. C'est le même code que pour R2, aux identifiants près.                                                                                                             |
| R2 depuis le serverless                                                 | Sans compte, seul le chemin réseau est testable. Un sous-domaine de compte inventé échoue à la poignée TLS ; l'hôte nu `r2.cloudflarestorage.com` présente un certificat expiré le 9 septembre 2026. Comportement identique depuis un poste local : aucun filtrage propre à Databricks observé. |
| Lecture et écriture authentifiées sur R2                                | **À vérifier avec LEM-34**, qui crée le bucket et les identifiants.                                                                                                                                                                                                                             |
| R2 comme emplacement externe Unity Catalog                              | Non testé : demande des identifiants R2 et un administrateur de métastore. À vérifier avec LEM-34.                                                                                                                                                                                              |

Chemin recommandé pour LEM-21, du plus simple au plus intégré :

1. Le pipeline d'ingestion dépose les fichiers bruts sur R2 (boto3, LEM-34).
2. Le job Databricks lit R2 avec boto3 et un secret Databricks
   (`dbutils.secrets`), copie dans le volume, traite, écrit le Parquet dans le
   volume puis le pousse sur R2. Le secret n'est jamais dans le dépôt.
3. Repli si R2 est inaccessible : envoi local vers le volume par le SDK, comme
   dans cet essai, puis export du Parquet par `files.download`.
4. Si un emplacement externe R2 fonctionne en Free Edition, Spark lit et
   écrit directement `r2://…` : à tester une fois le bucket créé.

## Limites de la Free Edition observées

- Serverless seulement, ni Spark UI, ni journaux Spark, ni configuration du
  calcul ; Spark Connect masque `sparkContext` et le nombre de partitions.
- 8 workers Python en parallèle au plus pendant la sonde, 1 Gio de mémoire
  visible chacun : un traitement pandas lourd par partition sera serré.
- Quota quotidien non publié ; aucun arrêt rencontré sur 5 runs terminés de
  moins de deux minutes chacun.
- Usage non commercial seulement : compatible avec un projet d'école.
- `system.billing.usage` publie la consommation avec plusieurs heures de
  retard : les runs du 27 novembre y figurent le 30, pas encore le run `l`.
- Le 30 novembre, le résolveur DNS local du poste (Tailscale) ne résolvait
  plus `*.cloud.databricks.com` alors que `1.1.1.1` le résout : CLI et SDK
  inutilisables depuis ce poste, renouvellement du jeton OAuth compris.

## Coût et quota

Consommation relevée le 30 novembre dans `system.billing.usage`, prix
catalogue dans `system.billing.list_prices` (`PREMIUM_JOBS_SERVERLESS_COMPUTE`,
0,35 USD par DBU) :

| Run       |    DBU | Équivalent prix catalogue                 |
| --------- | -----: | ----------------------------------------- |
| `s` (1er) | 0,4533 | 0,16 USD                                  |
| `s`       | 0,3757 | 0,13 USD                                  |
| `m`       | 0,4201 | 0,15 USD                                  |
| `m`       | 0,4051 | 0,14 USD                                  |
| `l`       |  n. d. | pas encore publié (retard de facturation) |

S'y ajoutent 0,74 DBU de SQL warehouse (lecture des tables système, 0,70 USD
par DBU au catalogue) et environ 0,39 DBU de stockage par jour.

- Coût facturé : 0 USD. La Free Edition ne facture pas ; rien de payant n'a
  été activé.
- En offre payante, un run coûterait environ 0,15 USD au prix catalogue, hors
  remises. Même un passage national quotidien resterait loin de l'enveloppe
  de 50 USD/mois.
- Un passage payant ne se justifie que pour une preuve multi-nœuds managée,
  et l'option Docker la rend inutile.

## Pour LEM-21

- Réutiliser `price_per_m2` et la comparaison DuckDB telles quelles ; le
  palier `l` (France entière, 2021-2025, 99 s) sert de premier passage national.
- Lire les fichiers départementaux, pas `full.csv.gz`, ou convertir une fois
  en Parquet.
- Garder la comparaison avec un calcul indépendant comme test de non-régression.
- Les mesures de `s`, `m` et `l` sont la référence de temps ; ne pas supposer
  de gain de vitesse sans comparaison avec une exécution sur une seule machine.

## Critères de LEM-13

| Critère                                                                     | État    | Preuve                                                                                                          |
| --------------------------------------------------------------------------- | ------- | --------------------------------------------------------------------------------------------------------------- |
| Versionner script, paramètres et références du jeu d'entrée                 | Fait    | `scripts/exploration/databricks_trial*.py`, section « Reproduire »                                              |
| Lecture, transformation, écriture Parquet ; comparaison au résultat attendu | Fait    | Paliers `s`, `m` et `l` : 4 537, 37 512 et 190 101 lignes identiques à DuckDB                                   |
| Mode de calcul et éléments observables ; plusieurs nœuds vérifiables ?      | Fait    | Serverless jobs ; tâches et 8 bacs à sable parallèles prouvés ; plusieurs nœuds non vérifiables en Free Edition |
| Évaluer la Free Edition ; documenter le choix et le coût d'un autre mode    | Fait    | Section « Options pour prouver plusieurs nœuds » ; rien de payant lancé                                         |
| Import/export et compatibilité avec R2                                      | Partiel | Volume ↔ poste et client S3 vérifiés ; R2 authentifié à vérifier avec LEM-34                                    |
| Volumes, temps, consommation, limites dans l'enveloppe de 50 USD/mois       | Fait    | Sections « Mesures » et « Coût et quota » : ~0,4 DBU par run, ~0,15 USD au catalogue, 0 USD facturé             |
| Réutilisation dans LEM-21                                                   | Préparé | Section « Pour LEM-21 »                                                                                         |
