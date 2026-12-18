# ADR-0004 — Les traitements tournent en Jobs Databricks

Statut : accepté (1er décembre 2026,
[LEM-17](https://linear.app/lemauvaiscoin/issue/LEM-17), à la suite de l'essai
[LEM-13](../trials/lem-13-databricks.md)).

## Contexte

Le bronze est dans R2 ([bronze.md](../bronze.md)). Il reste à produire le
silver (Parquet nettoyé) et le gold (indicateurs), puis à publier le gold dans
PostgreSQL. Databricks propose deux façons de le faire :

- un **Job** : un script PySpark soumis à la demande ou planifié ;
- un **ETL pipeline** (Lakeflow, ex-Delta Live Tables) : des tables
  déclaratives que Databricks matérialise dans son catalogue.

## Décision

Chaque traitement est un Job Databricks en serverless, sur la Free Edition :
un script PySpark versionné dans le dépôt, soumis par `jobs submit`.

| Étape  | Lit                         | Écrit                                                         |
| ------ | --------------------------- | ------------------------------------------------------------- |
| Silver | `raw/<jeu>/<version>/` (R2) | `silver/<jeu>/<version>/` en Parquet (R2)                     |
| Gold   | `silver/` (R2)              | `gold/<périmètre>/<publication>/` en Parquet (R2)             |
| Publie | `gold/` (R2)                | Tables d'indicateurs PostgreSQL, rattachées à une publication |

Les lignes écartées vont dans MongoDB `rejects`
([ADR-0003](0003-mongodb-pour-la-tracabilite-et-les-documents.md)). La
publication suit le modèle de
[ADR-0005](0005-modele-geographique-millesime.md) : une version validée
remplace la précédente en une transaction.

## Raisons

- C'est le chemin mesuré dans LEM-13 : job PySpark serverless, lecture et
  écriture hors du catalogue, secrets du scope `homepedia`.
- Nos sorties vivent dans R2 et PostgreSQL. Un ETL pipeline écrit dans le
  catalogue Databricks : il faudrait recopier ses tables vers R2 puis PostgreSQL.
- Un script se lit, se teste et se relance seul ; l'ordre des étapes reste
  explicite.

## Conséquences

- Pas de lignage ni de contrôles de qualité déclaratifs fournis par
  Databricks : les effectifs, les exclusions et les rejets sont comptés dans
  le job et conservés (MongoDB, publication).
- L'enchaînement silver → gold → publication est à notre charge : un job par
  étape, relançable sans effet de bord (une version déjà écrite est sautée ou
  remplacée entièrement). Amendement du 2 décembre 2026 : le silver et le gold
  d'un thème sortent du même Job (`spark_job.py`, un run par thème) ; la
  publication reste une étape à part ([pipeline.md](../pipeline.md)).
- La Free Edition n'offre qu'un calcul serverless : son Query Profile montre le
  parallélisme des tâches, mais ne permet pas de lister les nœuds. La preuve
  d'exécution distribuée sur plusieurs workers distincts est donc portée par
  l'essai sur cluster Spark Docker ([LEM-80](../trials/lem-80-spark-cluster.md)).
- Non vérifié : la disponibilité des ETL pipelines en Free Edition et leur
  écriture vers R2. Réviser cet ADR si le projet passe sur un catalogue
  Databricks.
