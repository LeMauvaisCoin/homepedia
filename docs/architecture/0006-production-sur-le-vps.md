# ADR-0006 — La production tourne sur le VPS et le pipeline y publie par défaut

Statut : accepté (3 décembre 2026, [LEM-74](https://linear.app/lemauvaiscoin/issue/LEM-74)).
Remplace, pour l'hébergement, la cible Vercel et Railway de
[deployment.md](../deployment.md).

## Contexte

L'[ADR-0001](0001-supabase-reserve-a-l-api.md) a placé la base sur un VPS
Oracle. L'API n'était déployée nulle part, le frontend visait Vercel, et le
pipeline remplissait la base locale de chaque poste : publier dans une base
hébergée demandait une décision humaine à chaque fois.

## Décision

1. Le VPS héberge tout : PostgreSQL/PostGIS, l'API et le frontend, dans
   `compose.production.yaml`. `compose.yaml` reste la base locale.
2. Le frontend et l'API partagent une origine : Caddy sert le build et relaie
   `/api`.
3. La base n'écoute que sur la boucle locale du VPS. On l'atteint par
   Tailscale ou par un tunnel SSH limité au port de la base. Le site est
   publié par Tailscale Funnel.
4. Le pipeline (`scripts/transformation`, `scripts/database/migrate.py`)
   écrit par défaut dans la base de production : `DATABASE_URL` vient du
   `.env` racine. Un essai local exporte l'URL de la base locale.
5. Le déploiement est manuel.

## Raisons

- Une seule machine, déjà payée, au lieu de trois fournisseurs : pas de
  quota Vercel ou Railway à suivre, pas de CORS, pas de latence entre l'API
  et la base.
- La base locale n'est plus la référence : chaque poste en avait une
  différente, et la production restait vide. Publier une fois, au même
  endroit pour tous, supprime la copie de données entre postes.
- Funnel fournit un certificat HTTPS et une adresse publique sans nom de
  domaine ni règle de pare-feu Oracle. Le tunnel SSH évite d'installer
  Tailscale chez chaque collaborateur et d'exposer PostgreSQL sur Internet.

## Conséquences

- Un `publish_gold.py` ou un `load_geography.py` lancé sans précaution modifie
  la production. L'essai local demande un `export DATABASE_URL` explicite.
- Les migrations restent une décision humaine, jamais la CI
  ([database.md](../database.md#production)).
- Le VPS est un point de défaillance unique, sans sauvegarde automatique pour
  l'instant. Les indicateurs se republient depuis le gold de R2 ; les
  sélections sauvegardées seraient perdues.
- L'adresse publique dépend du nom Tailscale de la machine et du port 8443.
  Un nom de domaine demandera d'ouvrir 80 et 443 chez Oracle.
- `bun run db:migrate`, l'API en développement et les tests visent toujours la
  base locale : leur `DATABASE_URL` vient de `package.json`, de
  `apps/api/.env` ou de la CI, pas du `.env` racine.

Non vérifié : le coût du VPS et sa tenue sous charge.
