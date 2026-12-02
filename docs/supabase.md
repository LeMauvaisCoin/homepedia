# Supabase : configuration et migrations

`supabase/` est l'unique source de vérité de la base. Le frontend n'y accède
jamais : voir [ADR-0001](architecture/0001-supabase-reserve-a-l-api.md).

| Chemin                 | Rôle                                                                |
| ---------------------- | ------------------------------------------------------------------- |
| `supabase/config.toml` | Configuration locale et distante : services désactivés, ports       |
| `supabase/migrations/` | Migrations SQL versionnées, appliquées dans l'ordre des horodatages |
| `supabase/seeds/`      | Jeu d'exemple, local et CI uniquement                               |

## Écrire une migration

```sh
bunx supabase migration new <nom_en_snake_case> --workdir .
# éditer supabase/migrations/<horodatage>_<nom>.sql
bun run supabase:reset        # rejoue tout depuis zéro, seed compris
bun run supabase:lint         # plpgsql_check sur le schéma public
bun run generate              # régénère tables.py depuis la base migrée
bun run test:integration
```

Règles :

- une migration fusionnée ne se modifie plus : corriger par une nouvelle ;
- toute nouvelle table active la RLS sans policy (ADR-0001) ;
- les codes géographiques sont des `text`, jamais des entiers ;
- après `bun run supabase:reset`, lancer `bun run generate` et committer
  `apps/api/src/homepedia_api/tables.py` avec la migration
  ([ADR-0002](architecture/0002-requetes-sqlalchemy-core.md)) ;
- rester compatible avec la version précédente de l'API le temps d'un
  déploiement (ajouter, migrer, puis retirer dans une migration ultérieure) ;
- décrire le retour arrière dans la PR : migration inverse, ou restauration
  lorsque la migration détruit des données.

La CI reconstruit la base depuis les migrations et le seed à chaque PR, puis
lance le lint SQL, les tests d'intégration et les scénarios Playwright.

## Schéma

| Table                           | Contenu                                                                     |
| ------------------------------- | --------------------------------------------------------------------------- |
| `geography_versions`            | Millésimes du COG ; un seul courant                                         |
| `territories`                   | Territoires par millésime et niveau, clé `(geography_version, level, code)` |
| `territory_code_aliases`        | Anciens codes de commune rattachés à la commune courante                    |
| `sources`                       | Familles de jeux de données, mêmes codes que `scripts/bronze`               |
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

Relations, règles et raisons :
[ADR-0005](architecture/0005-modele-geographique-millesime.md). Les
traitements qui remplissent ces tables :
[ADR-0004](architecture/0004-traitements-en-jobs-databricks.md) et
[pipeline.md](pipeline.md).

## Déployer depuis son poste

Les migrations sont suivies dans Git mais **ne sont jamais appliquées par la
CI** : le déploiement reste une décision humaine, depuis un poste local.

Une seule fois par poste :

```sh
bunx supabase login
bunx supabase link --project-ref wrahjubnsmbfmgnrepha --workdir .
```

Puis, depuis `main` à jour :

```sh
bun run supabase:deploy:plan   # liste les migrations en attente, sans rien appliquer
bun run supabase:deploy        # applique les migrations, puis pousse config.toml
```

La CLI affiche les changements et demande confirmation dans un terminal
interactif. En exécution non interactive, elle peut les accepter automatiquement :
examiner aussi `bunx supabase config diff` avant de pousser la configuration.
Le seed n'est pas poussé (`--include-seed` n'est jamais utilisé). L'état du
lien (`supabase/.temp/`) reste local et ignoré par Git.

## Projet hébergé

Le projet [homepedia](https://supabase.com/dashboard/project/wrahjubnsmbfmgnrepha)
est hébergé dans l'organisation **Homepedia**, en **Europe / Irlande
(`eu-west-1`)**, sur PostgreSQL 17 et l'offre gratuite. Sa référence publique
est `wrahjubnsmbfmgnrepha` ; ce n'est pas un identifiant secret.

La Data API est désactivée. La connexion applicative reste réservée à
FastAPI via `DATABASE_URL`, conservée dans l'environnement du serveur.
Le développement local garde sa base et son jeu d'exemple indépendants.

Quelle adresse mettre dans `DATABASE_URL` :

| Client                                             | Accès                                                                                                                       |
| -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| API et MCP sur Railway                             | Connexion directe, `db.wrahjubnsmbfmgnrepha.supabase.co:5432`. Elle est en IPv6 : activer l'IPv6 sortant du service Railway |
| Poste de développement, GitHub Actions, Databricks | Pooler en mode session, `aws-1-eu-west-1.pooler.supabase.com:5432` (IPv4)                                                   |

L'API garde déjà son propre pool de connexions : un pooler externe ne lui
apporte rien. Le mode transaction (port `6543`) vise le serverless ; il perd
l'état de session (`SET`, `LISTEN/NOTIFY`, verrous consultatifs) et Supabase
n'y garantit pas les requêtes préparées. L'API fonctionne quand même à
travers lui, requêtes préparées désactivées
([ADR-0002](architecture/0002-requetes-sqlalchemy-core.md)).

La migration `20261201160311_geographic_model.sql` (LEM-17) n'est pas encore
appliquée au projet hébergé. La migration
`20260918120000_example_territories.sql` a été appliquée lors
de l'initialisation du projet : PostGIS est installé, `public.territories`
active la RLS sans policy et la table reste vide. Aucun seed n'a été poussé.
Les options `enabled = false` des services dans `config.toml` pilotent la
pile locale ; elles ne garantissent pas l'arrêt de chaque service hébergé.
La désactivation de la Data API distante est vérifiée dans le dashboard
(Integrations → Data API → Settings). La CLI 2.117.0 signale encore
`api.enabled = true` dans `config diff` alors que ce réglage y est désactivé.
Aucune preview automatique par PR ni aucun déploiement GitHub n'est activé.

Le lien CLI reste dans `supabase/.temp/`, ignoré par Git. Le mot de passe de
la base ne doit pas être ajouté à la PR ou aux fichiers d'exemple.
Le déploiement de l'API et du frontend reste suivi dans
[LEM-34](https://linear.app/lemauvaiscoin/issue/LEM-34).
