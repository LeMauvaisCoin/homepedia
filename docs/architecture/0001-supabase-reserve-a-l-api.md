# ADR-0001 — Supabase n'est accessible que par l'API

Statut : accepté (18 septembre 2026, [LEM-9](https://linear.app/lemauvaiscoin/issue/LEM-9)),
amendé le 2 décembre 2026 : la base n'est plus un projet Supabase (voir la fin).

## Contexte

Le frontend est une SPA. Supabase permettrait au navigateur d'interroger
PostgreSQL directement (PostgREST, supabase-js) sous contrôle de la RLS.
L'architecture retenue place pourtant les services métier Python entre la
base et tous les clients : interface, API publique et MCP.

## Décision

Aucun client ne parle à PostgreSQL : seuls les services Python le font.
L'API FastAPI aujourd'hui, puis le MCP à travers les mêmes fonctions de
requête, et les pipelines pour publier. La Data API, Auth, Realtime, Storage
et les Edge Functions sont désactivés dans `supabase/config.toml`. Chaque
table active la RLS sans policy : si la Data API était rouverte par erreur,
les rôles `anon` et `authenticated` ne verraient rien. L'API se connecte avec
un rôle serveur qui contourne la RLS, et écrit ses requêtes avec SQLAlchemy
Core ([ADR-0002](0002-requetes-sqlalchemy-core.md)).

## Raisons

- Les requêtes du produit (agrégations, comparaisons, filtres spatiaux,
  pagination avec effectifs et provenance) ne s'expriment pas dans PostgREST
  sans fonctions SQL, ce qui dupliquerait la logique partagée avec le MCP.
- L'identité vient de Clerk et FastAPI vérifie les jetons : un accès direct
  imposerait l'intégration Clerk ↔ Supabase, des policies par table et leurs
  tests pgTAP, soit un second système d'autorisation.
- Un seul contrat typé : Pydantic → OpenAPI → `packages/api-client`. Pas de
  types Supabase générés ni de supabase-js dans le frontend.
- L'expérience n'y perd pas : le saut réseau supplémentaire reste dans la
  même région, et la fluidité vient du cache et du préchargement de TanStack
  Query.

## Conséquences

- Pas de tests RLS tant que cette décision tient.
- Le temps réel (suivi des ingestions, flux contextuel) passera par l'API
  (SSE ou WebSocket). Rouvrir Realtime pour ce seul besoin resterait possible
  et demanderait de réviser cet ADR.

## Amendement du 2 décembre 2026 : PostgreSQL sans Supabase

La base devient un PostgreSQL 17 avec PostGIS, sans les services de Supabase.
En local, un conteneur décrit par `compose.yaml`. En production, un PostgreSQL
auto-hébergé, sur Railway ou sur un VPS : l'hébergeur reste à choisir selon
le prix ([LEM-74](https://linear.app/lemauvaiscoin/issue/LEM-74)).

Ce qui ne change pas : aucun client ne parle à la base, seuls les services
Python le font.

Raisons :

- L'offre gratuite de Supabase plafonne la base à 500 Mo. Les 26 thèmes
  publiés en local en occupent déjà 419, sans les ventes détaillées ni le
  zonage d'urbanisme.
- Le projet n'utilisait de Supabase que PostgreSQL : Data API, Auth, Realtime,
  Storage et Edge Functions étaient désactivés. L'API et les pipelines s'y
  connectent par `DATABASE_URL`, et rien n'y change.

Ce qui change :

- `supabase/` devient `database/`. La CLI Supabase quitte le dépôt : les
  migrations sont appliquées par `scripts/database/migrate.py`
  ([database.md](../database.md)).
- Sans Data API, la RLS sans policy ne protège plus rien : elle n'est plus
  demandée pour les nouvelles tables. Les tables existantes la gardent, donc
  le rôle de l'API doit en être propriétaire.
- Le lint `plpgsql_check` et Studio, fournis par la CLI, disparaissent.
- Le projet Supabase hébergé, resté vide, a été supprimé le même jour.

Non vérifié : le prix et l'offre PostGIS de Railway ou d'un VPS, et les
migrations sur un autre PostgreSQL que l'image locale.

## Amendement du 3 décembre 2026 : la base sur un VPS Oracle

L'hébergeur de la base est choisi : un PostgreSQL 17 avec PostGIS,
auto-hébergé sur un VPS Oracle. Railway n'est plus envisagé pour la base.
L'installation reste à faire ([database.md](../database.md#production)).

Non vérifié : le coût du VPS, les sauvegardes et les migrations sur ce
PostgreSQL.
