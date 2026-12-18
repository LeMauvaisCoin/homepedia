# ADR-0001 — La base n'est accessible que par l'API

Statut : accepté (18 septembre 2026, [LEM-9](https://linear.app/lemauvaiscoin/issue/LEM-9)),
amendé le 2 et le 3 décembre 2026
([LEM-74](https://linear.app/lemauvaiscoin/issue/LEM-74)).

## Contexte

Le frontend est une SPA. Un service exposant PostgreSQL au navigateur
permettrait de l'interroger directement. L'architecture retenue place pourtant
les services métier Python entre la base et tous les clients : interface, API
publique et MCP.

## Décision

Aucun client ne parle à PostgreSQL : seuls les services Python le font.
L'API FastAPI aujourd'hui, puis le MCP à travers les mêmes fonctions de
requête, et les pipelines pour publier. L'API se connecte avec un rôle serveur
et écrit ses requêtes avec SQLAlchemy Core
([ADR-0002](0002-requetes-sqlalchemy-core.md)).

La base est un PostgreSQL 17 avec PostGIS : en local un conteneur décrit par
`compose.yaml`, en production un PostgreSQL auto-hébergé sur le VPS Oracle
([ADR-0006](0006-production-sur-le-vps.md), [database.md](../database.md)).

## Raisons

- Les requêtes du produit (agrégations, comparaisons, filtres spatiaux,
  pagination avec effectifs et provenance) s'écrivent une fois en Python et
  servent l'interface comme le MCP.
- L'identité vient de Clerk et FastAPI vérifie les jetons : un accès direct
  demanderait un second système d'autorisation dans la base.
- Un seul contrat typé : Pydantic → OpenAPI → `packages/api-client`.
- L'expérience n'y perd pas : la fluidité vient du cache et du préchargement
  de TanStack Query.

## Conséquences

- Les premières tables activent la RLS sans policy ; elle n'est pas demandée
  pour les nouvelles. Le rôle de l'API doit être propriétaire de ces tables
  pour que la RLS ne le bloque pas.
- Le temps réel (suivi des ingestions, flux contextuel) passera par l'API
  (SSE ou WebSocket).
- Les migrations sont appliquées par `scripts/database/migrate.py`.

Non vérifié : les sauvegardes du PostgreSQL de production.
