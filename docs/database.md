# Base de données : image, migrations et schéma

La base est un PostgreSQL 17 avec PostGIS, sans service autour. `database/`
est son unique source de vérité. Le frontend n'y accède jamais : voir
[ADR-0001](architecture/0001-supabase-reserve-a-l-api.md).

| Chemin                        | Rôle                                                                |
| ----------------------------- | ------------------------------------------------------------------- |
| `compose.yaml`                | Base locale : port `55322`, volume `homepedia_db`                   |
| `database/Dockerfile`         | Image officielle `postgres:17` avec le paquet PostGIS               |
| `database/init.sql`           | Schéma `extensions` et `search_path`, à la création du volume       |
| `database/migrations/`        | Migrations SQL versionnées, appliquées dans l'ordre des horodatages |
| `database/seeds/`             | Jeu d'exemple, local et CI uniquement                               |
| `scripts/database/migrate.py` | Applique les migrations en attente                                  |

`bun run db:start` lance le conteneur puis `migrate.py`. Celui-ci applique
chaque fichier absent de la table `migrations.applied`, dans sa propre
transaction : un fichier en erreur ne laisse aucune trace et arrête la
commande. Une base qui n'avait encore aucune migration reçoit aussi le jeu
d'exemple.

Les données vivent dans le volume Docker `homepedia_db`. `bun run db:stop` le
garde ; `bun run db:reset` le supprime, indicateurs publiés compris.

## Écrire une migration

```sh
# créer database/migrations/<AAAAMMJJHHMMSS>_<nom_en_snake_case>.sql
bun run db:migrate            # applique les migrations en attente
bun run generate              # régénère tables.py depuis la base migrée
bun run test:integration
```

Règles :

- une migration fusionnée ne se modifie plus : corriger par une nouvelle ;
- les codes géographiques sont des `text`, jamais des entiers ;
- les types et fonctions PostGIS s'écrivent avec leur schéma (`extensions.`) ;
- après une migration, lancer `bun run generate` et committer
  `apps/api/src/homepedia_api/tables.py` avec elle
  ([ADR-0002](architecture/0002-requetes-sqlalchemy-core.md)) ;
- rester compatible avec la version précédente de l'API le temps d'un
  déploiement (ajouter, migrer, puis retirer dans une migration ultérieure) ;
- décrire le retour arrière dans la PR : migration inverse, ou restauration
  lorsque la migration détruit des données.

Les migrations fusionnées activent la RLS sans policy : c'était la règle tant
que la base était un projet Supabase. Elle ne s'applique plus aux nouvelles
tables (amendement de l'ADR-0001).

La CI reconstruit la base depuis les migrations et le seed à chaque PR, puis
lance les tests d'intégration et les scénarios Playwright.

## Schéma

| Table                           | Contenu                                                                     |
| ------------------------------- | --------------------------------------------------------------------------- |
| `saved_selections`              | Recherches et comparaisons sauvegardées par compte Clerk                    |
| `geography_versions`            | Millésimes du COG ; un seul courant                                         |
| `territories`                   | Territoires par millésime et niveau, clé `(geography_version, level, code)` |
| `territory_code_aliases`        | Anciens codes de commune rattachés à la commune courante                    |
| `sources`                       | Familles de jeux de données, mêmes codes que `scripts/ingestion`            |
| `datasets`                      | Versions collectées d'une source (préfixe bronze)                           |
| `publications`                  | Versions publiées des indicateurs, une `published` par périmètre            |
| `publication_datasets`          | Jeux utilisés par une publication                                           |
| `indicators`                    | Définition, unité et source de chaque indicateur publié                     |
| `sales_indicators`              | Indicateurs de ventes par territoire, année, type de logement et de vente   |
| `income_indicators`             | Niveau de vie médian et taux de pauvreté par territoire (Filosofi)          |
| `population_indicators`         | Population et tranches d'âge par territoire et recensement                  |
| `employment_indicators`         | Actifs, actifs occupés et chômeurs de 15 à 64 ans par territoire            |
| `housing_indicators`            | Logements par occupation, type et statut d'occupation par territoire        |
| `facilities_indicators`         | Nombre d'équipements par domaine de la BPE et par territoire                |
| `rents_indicators`              | Loyer d'annonce au m² par commune ou arrondissement et par segment          |
| `risks_indicators`              | Catastrophes naturelles, plans de prévention et risques majeurs par commune |
| `energy_indicators`             | Diagnostics DPE par étiquette et consommation médiane par territoire        |
| `businesses_indicators`         | Unités légales et établissements par secteur, territoire et année           |
| `business_creations_indicators` | Créations d'entreprises et d'établissements par territoire et année         |
| `vacancy_indicators`            | Logements vacants du parc privé par commune ou arrondissement et millésime  |
| `consumption_indicators`        | Électricité et gaz du secteur résidentiel par commune et année              |
| `crime_indicators`              | Faits de délinquance enregistrés par commune, année et indicateur           |
| `primary_schools_indicators`    | Écoles et leur indice de position sociale par commune et rentrée            |
| `middle_schools_indicators`     | Collèges et leur indice de position sociale par commune et rentrée          |
| `medical_access_indicators`     | Accessibilité aux médecins généralistes (APL) par territoire et année       |
| `fibre_indicators`              | Locaux et locaux raccordables à la fibre par territoire                     |
| `radon_indicators`              | Classe de potentiel radon par commune ou arrondissement                     |
| `condominiums_indicators`       | Copropriétés immatriculées et leurs lots par territoire                     |
| `construction_indicators`       | Autorisations et logements autorisés par territoire et année                |
| `social_housing_indicators`     | Logements sociaux et leurs étiquettes énergie par territoire                |
| `high_schools_indicators`       | Lycées, taux de réussite et valeur ajoutée par commune et session           |
| `water_indicators`              | Prélèvements du contrôle sanitaire de l'eau et non-conformités par commune  |
| `coastline_indicators`          | Communes inscrites au décret sur le recul du trait de côte                  |
| `land_cover_indicators`         | Hectares par grand poste d'occupation du sol et par territoire              |
| `addresses_indicators`          | Adresses, voies et adresses certifiées de la BAN par territoire             |
| `urban_zones`                   | Zones des PLU et PLUi : type, libellé et polygone, rattachées à une commune |

Le schéma privé `collection_queue` contient la file Procrastinate et l’historique des [collectes administrées](administration-collectes.md).

Relations, règles et raisons :
[ADR-0005](architecture/0005-modele-geographique-millesime.md). Les
traitements qui remplissent ces tables :
[ADR-0004](architecture/0004-traitements-en-jobs-databricks.md) et
[pipeline.md](pipeline.md).

## Production

La base de production est un PostgreSQL auto-hébergé sur un VPS Oracle
(amendement du 3 décembre 2026 de l'ADR-0001). Décidé, pas encore installé.
Ce que le VPS doit offrir :

- PostgreSQL 17 avec le paquet PostGIS ;
- plus de 2 Go de disque : la base locale pèse 419 Mo avec 26 thèmes, sans
  les ventes détaillées ni le zonage d'urbanisme.

Sur une base neuve, exécuter une fois les deux instructions de
`database/init.sql`, avec le nom de la base à la place de `postgres`. Puis
appliquer les migrations depuis un poste, `DATABASE_URL` désignant la base
hébergée :

```sh
DATABASE_URL=… uv run scripts/database/migrate.py   # jamais --seed
```

Les migrations **ne sont jamais appliquées par la CI** : c'est une décision
humaine. Le rôle utilisé par l'API doit être propriétaire des tables : les
tables existantes ont la RLS active sans policy, que seul leur propriétaire
contourne.

L'ancien projet Supabase hébergé (`wrahjubnsmbfmgnrepha`, offre gratuite) a
été supprimé le 2 décembre 2026. Il ne contenait que la première migration
et une table `territories` vide.
