# LEM-80 — Preuve d'exécution Spark multi-nœuds (Docker)

Essai pour [LEM-80](https://linear.app/lemauvaiscoin/issue/LEM-80), en complément de
[LEM-13](lem-13-databricks.md) et de [ADR-0004](../architecture/0004-traitements-en-jobs-databricks.md).

## Pourquoi cet essai ?

Nos traitements tournent sur **Databricks Free Edition** (mode _serverless_) : le
_Query Profile_ montre que le calcul est parallélisé, mais l'offre gratuite ne
donne pas accès à la Spark UI ni à la liste des machines.

Pour prouver que le même job PySpark sait répartir son travail sur plusieurs
nœuds, on a lancé un **mini-cluster Spark sous Docker** : **1 master + 3 workers**
(2 cœurs et 1 Go de RAM par worker), plus un **History Server** pour garder la
Spark UI consultable après le run.

## Jeu de données et job exécuté

- **Entrée** : `dvf.csv.gz` (DVF géolocalisée France entière, 5 ans, 609,5 Mo
  compressés, **20 065 182 lignes**), le fichier bronze stocké dans R2.
- **Job** : [databricks_trial_job.py](../../scripts/exploration/databricks_trial_job.py)
  (calcul du prix médian au m² par commune, année et type de logement → **218 223
  lignes** en sortie, plus une sonde de 18 tâches de 2 s qui relève l'hôte de
  chaque exécution).
- **Contrôle** : sortie Parquet de chaque mode comparée à DuckDB via
  [verify_spark_cluster.py](../../scripts/validation/verify_spark_cluster.py).

## Preuve : les tâches tournent bien sur 3 workers distincts

Sur la Spark UI du cluster (`app-20261218085545-0000`, `lem80-cluster-3workers`),
les **54 tâches** du job sont réparties sur **3 exécuteurs** portés par **3
conteneurs / IP différents** (le driver ne fait aucune tâche) :

| Exécuteur | Conteneur (IP)                     | Cœurs | Tâches | Temps cumulé | Shuffle lu / écrit |
| --------- | ---------------------------------- | ----: | -----: | -----------: | -----------------: |
| `0`       | `spark-worker-2` (`192.168.107.4`) |     2 |     19 |      118,2 s |  222,6 / 235,7 MiB |
| `1`       | `spark-worker-1` (`192.168.107.6`) |     2 |     18 |       69,9 s |   154,2 / 55,6 MiB |
| `2`       | `spark-worker-3` (`192.168.107.5`) |     2 |     17 |      124,7 s |  240,4 / 326,0 MiB |
| `driver`  | `spark-master` (`192.168.107.3`)   |     0 |      0 |            — |          0 / 0 MiB |

La sonde Python confirme **3 hostnames distincts**, **3 IP distinctes** et **6
processus Python** (2 par worker).

![Spark Master UI : 3 workers actifs et application terminée](lem-80-spark-master.png)

![Spark UI onglet Executors : 54 tâches réparties entre 3 exécuteurs (19, 18 et 17)](lem-80-spark-executors.png)

## Comparaison : cluster vs local vs DuckDB

Même fichier (`20 065 182` lignes), même code PySpark, **0 écart avec DuckDB**
dans tous les cas (`0` ligne manquante, `0` différence de comptage, écart de
médiane `0,0 €`) :

| Mode                           | Hôtes / cœurs           | Lecture + comptage | Calcul + écriture | Sonde (18 × 2 s) | Total (mur) | Écart DuckDB |
| ------------------------------ | ----------------------- | -----------------: | ----------------: | ---------------: | ----------: | ------------ |
| **Cluster Docker (3 workers)** | 3 conteneurs / 6 cœurs  |             18,6 s |        **92,6 s** |            9,5 s |   **128 s** | **0**        |
| **Spark `local[*]`**           | 1 conteneur / 8 threads |             27,9 s |           145,5 s |            8,8 s |       189 s | **0**        |
| **Spark `local[1]`**           | 1 conteneur / 1 thread  |             16,5 s |           167,7 s |           38,9 s |       229 s | **0**        |
| **DuckDB local** _(référence)_ | 1 processus             |                  — |            79,7 s |                — |      79,7 s | référence    |

_(Pour rappel, sur Databricks Free Edition dans [LEM-13](lem-13-databricks.md),
le même calcul sur 5 ans en fichiers départementaux prenait ~25 s de calcul pur
et ~95 s bout en bout.)_

## Limites observées (à expliquer en soutenance)

1. **Une seule machine physique** : les 3 workers partagent le même processeur,
   la même RAM (4 Go dans la VM Docker) et le même disque (`distinct_boot_ids = 1`).
   Ce cluster prouve la **répartition des tâches** entre nœuds, pas un gain de
   vitesse multi-machines.
2. **Un `.csv.gz` unique ne se découpe pas à la lecture** : la décompression du
   fichier de 609 Mo se fait sur une seule tâche (~18 s), puis le calcul
   (`groupBy`, `join`, médiane) est distribué sur les 3 workers (617 MiB de
   shuffle). En production, découper en plusieurs fichiers ou en Parquet
   parallélise aussi la lecture.
3. **Pourquoi le cluster bat `local[*]` ici** : séparer la mémoire en 3 petites
   JVM (768 Mo chacune) a réduit les pauses de _garbage collector_ par rapport à
   une seule JVM traitant 20 millions de lignes.
4. **Pourquoi garder Databricks pour les vrais traitements** : sur un portable,
   la RAM limite vite le volume ; Databricks serverless évite d'administrer un
   cluster et reste gratuit dans notre enveloppe.

## Reproduire

```sh
# 1. Créer le dossier de données avant de démarrer Docker (évite une création en root:root sous Linux)
#    et y placer dvf.csv.gz (.cache/lem-80/dvf.csv.gz)
mkdir -p .cache/lem-80

# 2. Démarrer le cluster (1 master + 3 workers + History Server)
docker compose -f scripts/validation/spark-cluster/compose.yaml up -d --build

# 3. Lancer le job sur le cluster
docker compose -f scripts/validation/spark-cluster/compose.yaml exec -T spark-master \
  /opt/spark/bin/spark-submit \
  --master spark://spark-master:7077 \
  --name lem80-cluster-3workers \
  --driver-memory 768m --executor-memory 768m --executor-cores 2 --total-executor-cores 6 \
  --conf spark.eventLog.enabled=true --conf spark.eventLog.dir=file:/opt/spark/events \
  --conf spark.sql.shuffle.partitions=24 \
  /jobs/databricks_trial_job.py /data/dvf.csv.gz /data/out-cluster 18

# 4. Vérifier l'égalité avec DuckDB et lire les métriques du History Server
uv run scripts/validation/verify_spark_cluster.py .cache/lem-80/dvf.csv.gz .cache/lem-80/out-cluster

# 5. Spark UI : http://localhost:8080 (Master) et http://localhost:18080 (History Server)
# 6. Arrêter le cluster
docker compose -f scripts/validation/spark-cluster/compose.yaml down
```
