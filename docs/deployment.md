# Déploiement et budget

Toute la production tourne sur un VPS Oracle (`VM.Standard.A1.Flex`, arm64,
région `eu-paris-1`) : PostgreSQL/PostGIS, l'API et le frontend, décrits par
[`compose.production.yaml`](../compose.production.yaml). Décision et raisons :
[ADR-0006](architecture/0006-production-sur-le-vps.md). La branche `staging`
passe par la CI et se vérifie avec la [pile locale](local-development.md).

## Services

| Service | Image                                           | Écoute sur le VPS | Rôle                                                      |
| ------- | ----------------------------------------------- | ----------------- | --------------------------------------------------------- |
| `db`    | [`database/Dockerfile`](../database/Dockerfile) | `127.0.0.1:5432`  | PostgreSQL 17 + PostGIS, volume `homepedia-production_db` |
| `api`   | [`apps/api/Dockerfile`](../apps/api/Dockerfile) | réseau Compose    | FastAPI, joint la base par le nom `db`                    |
| `web`   | [`apps/web/Dockerfile`](../apps/web/Dockerfile) | `127.0.0.1:8080`  | Caddy : sert le build Vite et relaie `/api` à l'API       |

Le frontend appelle `/api` sur sa propre origine
([`Caddyfile`](../apps/web/Caddyfile)), comme en développement : aucune
configuration CORS. Aucun port n'est ouvert sur Internet par Docker.

## Accès

| Quoi                | Adresse                                                           | Pour qui                                                     |
| ------------------- | ----------------------------------------------------------------- | ------------------------------------------------------------ |
| Site et API         | `https://omr-agent.tail3c0299.ts.net:8443` (API : `/api`)         | Tailnet de Bastien ; public une fois Tailscale Funnel activé |
| Base, par Tailscale | `100.119.115.97:5432`                                             | Machines du tailnet de Bastien                               |
| Base, par tunnel    | `ssh -N -L 55432:127.0.0.1:5432 homepedia-tunnel@158.178.200.101` | Collaborateurs, sans Tailscale                               |

Le compte `homepedia-tunnel` n'a pas de shell et ses clés ne permettent que ce
transfert de port. Il porte les clés SSH publiques GitHub des membres de
l'organisation. Pour ajouter quelqu'un, ajouter sa clé à
`/home/homepedia-tunnel/.ssh/authorized_keys` avec le même préfixe
`restrict,port-forwarding,permitopen="127.0.0.1:5432"`.

Avec le tunnel ouvert, la base de production répond sur `127.0.0.1:55432`.
Bastien transmet le mot de passe ; il ne va jamais dans Git.

## Configuration

Le fichier `~/homepedia/.env` du VPS (mode `600`) contient les secrets :

| Variable                                                    | Rôle                                                                                                                    |
| ----------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `POSTGRES_PASSWORD`                                         | Obligatoire. Mot de passe de la base, lu par `db` et `api`                                                              |
| `CLERK_JWT_KEY`, `CLERK_ISSUER`, `CLERK_AUTHORIZED_PARTIES` | Facultatif : [comptes](accounts.md)                                                                                     |
| `VITE_CLERK_PUBLISHABLE_KEY`, `VITE_MAPBOX_TOKEN`           | Facultatif, public : passé au build du frontend                                                                         |
| `MONGODB_URI`                                               | Facultatif : [administration des collectes](administration-collectes.md) et routes `/v1/urban-planning` (503 sans elle) |
| `MCP_RESOURCE_URL`, `MCP_ISSUER_URL`, `MCP_JWKS_URL`        | Facultatif : [MCP](../apps/docs/guides/mcp.mdx) sur `/api/mcp`                                                          |

Compose fixe `ENVIRONMENT=production` et `DATABASE_URL`. Les manifestes et
rejets restent dans MongoDB Atlas, les fichiers dans R2
([bronze.md](bronze.md#stockage)).

## Déployer

### Déploiement automatique (GitHub Actions)

Le workflow [`.github/workflows/deploy.yml`](../.github/workflows/deploy.yml)
déploie automatiquement sur le VPS Oracle dès que la CI passe sur `main`
(`workflow_run`), et reste déclenchable manuellement depuis l'onglet _Actions_
(`workflow_dispatch`, avec choix éventuel de révision pour un retour arrière).

Il exporte uniquement les fichiers versionnés du commit validé (`git archive`),
synchronise `~/homepedia` par `rsync --delete` sans jamais toucher à
`~/homepedia/.env` (`--filter='P .env'`), reconstruit et relance les services
via `docker compose -f compose.production.yaml up -d --build --wait`, vérifie
`/api/health` et `/api/health/ready`, préchauffe `/api/v1/catalogue` puis
nettoie les images Docker orphelines. Les migrations SQL restent toujours
manuelles (voir ci-dessous).

Secrets à configurer une seule fois dans l'environnement GitHub `production`
(ou au niveau du dépôt `LeMauvaisCoin/homepedia`) :

| Secret                | Obligatoire | Valeur                                                                             |
| --------------------- | ----------- | ---------------------------------------------------------------------------------- |
| `VPS_HOST`            | Oui         | Adresse IP ou nom d'hôte du VPS Oracle (ex. `158.178.200.101`)                     |
| `VPS_SSH_KEY`         | Oui         | Clé privée SSH dédiée (`ed25519`), dont la clé publique est dans `authorized_keys` |
| `VPS_SSH_KNOWN_HOSTS` | Oui         | Empreinte du VPS générée par `ssh-keyscan -H <VPS_HOST>`                           |
| `VPS_USER`            | Non         | Utilisateur SSH sur le VPS (`ubuntu` par défaut)                                   |
| `VPS_PORT`            | Non         | Port SSH (`22` par défaut)                                                         |

Préparation unique d'une clé de déploiement :

```sh
ssh-keygen -t ed25519 -N "" -C "github-actions-homepedia-deploy" -f ~/.ssh/homepedia_deploy
ssh-copy-id -i ~/.ssh/homepedia_deploy.pub ubuntu@<VPS_HOST>
ssh-keyscan -H <VPS_HOST>   # valeur pour VPS_SSH_KNOWN_HOSTS
```

### Déploiement manuel (secours)

Depuis un poste qui a l'accès SSH `ubuntu` au VPS (`<vps>` : son alias SSH),
`rsync` synchronise le dépôt en retirant les fichiers supprimés tout en
protégeant `~/homepedia/.env` :

```sh
rsync -az --delete --filter=':- .gitignore' --filter='P .env' --exclude='.git' --exclude='.env' ./ <vps>:~/homepedia/
ssh <vps> 'cd ~/homepedia && docker compose -f compose.production.yaml up -d --build --wait'
```

Première installation d'un VPS : installer Docker, créer `~/homepedia/.env`
avec `POSTGRES_PASSWORD=$(openssl rand -hex 24)`, déployer, puis publier les
ports avec Tailscale :

```sh
sudo tailscale serve --bg --tcp 5432 tcp://127.0.0.1:5432         # base, tailnet seulement
sudo tailscale funnel --bg --https=8443 http://127.0.0.1:8080     # site, public
```

Le port 443 du VPS sert déjà un autre projet : ne pas le réutiliser.

## Migrations et contrôles après fusion

1. Vérifier la révision, le résultat de la CI et les [migrations PostgreSQL](database.md#écrire-une-migration).
   Pour une migration destructive, valider la sauvegarde et le retour arrière.
2. Appliquer les migrations depuis un poste, avant de déployer l'API qui en
   dépend : `uv run --env-file .env scripts/database/migrate.py`, jamais
   `--seed`. Les changements de schéma incompatibles suivent une séquence
   d'ajout, de migration des données et de retrait dans une version ultérieure.
3. Déployer, puis vérifier `/api/health` et `/api/health/ready`. Ouvrir le
   site, chercher une commune et recharger une URL avec des paramètres.

Il n'y a pas encore de sauvegarde automatique de la base. Les indicateurs se
republient depuis le gold de R2 ([pipeline.md](pipeline.md)) ; les sélections
sauvegardées des comptes seraient perdues.

## Observations locales du 1er décembre 2026

Pour reproduire la mesure, construire l'image avec `docker build -f apps/api/Dockerfile .` depuis la racine
et le client avec `VITE_API_URL=http://127.0.0.1:18468 bun run build` dans
`apps/web`. Faire tourner une instance de l'API en mode production avec la base locale démarrée par `bun run db:start`.

| Observation                                                                        |              Valeur |
| ---------------------------------------------------------------------------------- | ------------------: |
| Requêtes réussies sur 30 s, à cinq requêtes par seconde                            |                 150 |
| CPU moyen sur l'intervalle, mesuré par le cgroup Docker                            |          0,020 vCPU |
| Mémoire cgroup après échauffement / maximum échantillonné toutes les deux secondes |        103 / 107 Mo |
| Corps HTTP moyen / latence p95 sur la machine locale                               | 341 octets / 3,4 ms |
| Taille de `apps/web/dist`, non compressé                                           |      566 060 octets |
| Taille PostgreSQL locale après migrations, avec douze communes                     |   17 263 763 octets |
| Taille de l'archive DVF sur cinq ans, relevée pendant l'essai national             |            609,5 Mo |

La charge alterne `/health/ready`, `/v1/territories?limit=5` et
`/v1/territories?q=lyon`. Le CPU correspond à la différence de `usage_usec`
dans `cpu.stat` divisée par la durée. La mémoire vient de `memory.current`.
Le relevé DVF vient de [l'inventaire des sources](trials/lem-6-ventes-geographie.md#sources-et-périodes).
La mesure locale couvre le jeu d'exemple, un worker et le réseau local.
Le volume de la publication nationale, les requêtes des nouveaux écrans,
la mémoire du MCP et les compteurs d'utilisation hébergés restent à relever.

## Estimation mensuelle

Tarifs publics consultés le 1er décembre 2026, en USD, hors taxes. Les quotas
s'apprécient à l'échelle du compte ou du projet selon le fournisseur.
Le chiffrage des services complémentaires de calcul, de carte et
d'authentification dépend de leur activation et de leurs propres quotas.

| Service                 | Hypothèse et calcul                                                                                                                                                                                                                                                                                                        |   USD/mois |
| ----------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------: |
| VPS Oracle              | PostgreSQL/PostGIS, API et frontend sur une `VM.Standard.A1.Flex` (2 OCPU, 12 Go, 200 Go). Coût à confirmer sur la facture Oracle.                                                                                                                                                                                         | À chiffrer |
| Atlas                   | Free (M0), à confirmer après mesure des documents et index, dans la limite de 512 Mo. [Tarifs](https://www.mongodb.com/pricing)                                                                                                                                                                                            |          0 |
| R2                      | Stockage Standard dans les 10 Go-mois, 1 million d'opérations de classe A et 10 millions de classe B inclus. La DVF mesurée représente 0,61 Go par copie avant silver et gold. Vérifier le total de tous les objets et versions, ainsi que le nombre d'opérations. [Tarifs](https://developers.cloudflare.com/r2/pricing/) |          0 |
| **Sous-total hors VPS** | **Les 50 USD du plafond restent disponibles pour le VPS et les éventuels dépassements.**                                                                                                                                                                                                                                   |      **0** |

Avant de confirmer un devis, relever le coût du VPS, la taille de la
publication dans PostgreSQL, l'espace Atlas avec index ainsi que les octets et
opérations R2 par classe. Comparer les relevés sur une période représentative
aux quotas et fixer des seuils d'alerte.
