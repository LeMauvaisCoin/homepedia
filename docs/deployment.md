# Déploiement et budget

Préparation de [LEM-34](https://linear.app/lemauvaiscoin/issue/LEM-34).
La cible comporte un seul environnement hébergé de production. La branche
`staging` passe par la CI et se vérifie avec la [pile locale](local-development.md).
Le budget ci-dessous est une estimation à partir d'un essai local et de
volumes documentés. Son périmètre couvre les cinq services demandés.

## Configuration à vérifier avant la mise en service

| Composant           | Configuration                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Vercel              | Projet Git avec `main` comme branche de production, racine `apps/web` et accès aux fichiers du monorepo. Utiliser le lockfile Bun du dépôt. Le [fichier Vercel](../apps/web/vercel.json) configure le build Vite, le routage SPA et l'arrêt du build Git hors `main`.                                                                                                                                                                                                                      |
| Railway             | Service API construit depuis la racine du dépôt. Définir `RAILWAY_DOCKERFILE_PATH=/apps/api/Dockerfile` et le chemin de vérification `/health/ready` avec un délai de 60 s dans la configuration du service. Relier la source Git à `main` et attendre la réussite de la CI avant le déploiement. Utiliser une région proche de PostgreSQL. Le [Dockerfile](../apps/api/Dockerfile) suit le `PORT` injecté par Railway. [Dockerfiles Railway](https://docs.railway.com/builds/dockerfiles) |
| PostgreSQL/PostGIS  | Prévoir PostgreSQL 17 avec PostGIS et plus de 2 Go de disque. La base est auto-hébergée sur un VPS Oracle, à installer ; son coût reste à confirmer. Voir les [prérequis et la procédure de migration](database.md).                                                                                                                                                                                                                                                                       |
| MongoDB Atlas et R2 | Les [manifestes et compteurs de rejet](pipeline.md#rejets) vont dans Atlas. Les [fichiers et manifestes versionnés](bronze.md#stockage) vont dans R2. Les jobs de collecte et de traitement détiennent seuls les accès nécessaires à ces opérations.                                                                                                                                                                                                                                       |

Le build Vercel reçoit `VITE_API_URL`, l'origine HTTPS publique de l'API.
Pour les fonctions de compte et de carte, voir les variables publiques
facultatives dans [la configuration web d'exemple](../apps/web/.env.example).
Le frontend reçoit uniquement les valeurs publiques prévues pour le navigateur.

Les variables de production de l'API sont `ENVIRONMENT=production`,
`DATABASE_URL` (secret) et `CORS_ALLOWED_ORIGINS` (origine HTTPS exacte du
frontend). Si les fonctions de compte sont activées, réserver la configuration
de vérification des jetons au service API, selon
[la configuration API d'exemple](../apps/api/.env.example).
Les fichiers `.env.example` servent à configurer le jeu local. Voir
[Développement local](local-development.md#configuration) pour la séparation
des environnements et [Bronze](bronze.md#lancer-une-collecte) pour les variables
de collecte.

Le même processus FastAPI sert le MCP sur `/mcp` quand ses trois variables OAuth sont configurées. Le [guide de connexion](../apps/docs/guides/mcp.mdx) détaille les URL et le scope requis. Le budget réserve une marge pour les appels MCP et le worker de collecte dédié.

## Migrations et contrôles après fusion

1. Vérifier la révision, le résultat de la CI et les [migrations PostgreSQL](database.md#écrire-une-migration).
   Examiner le plan des migrations en attente et les changements de configuration.
   Pour une migration destructive, valider la sauvegarde et le retour arrière.
2. Coordonner l'application des migrations autorisées avec le déploiement Git.
   Les changements de schéma incompatibles suivent une séquence d'ajout, de
   migration des données et de retrait dans une version ultérieure. Le jeu
   d'exemple reste local.
3. Vérifier que les versions actives Vercel et Railway correspondent au
   commit revu et fusionné sur `main`. Vérifier `GET /health` et
   `GET /health/ready` sur l'API. Ouvrir le site, chercher une commune et
   recharger une URL avec des paramètres.
4. Suivre `/health/ready` dans le temps. Railway vérifie ce chemin avant
   d'activer une nouvelle version. Le suivi continu relève de la supervision
   externe. La sonde exécute une requête simple et la vérification fonctionnelle
   confirme que les données attendues sont servies.

## Observations locales du 1er décembre 2026

Pour reproduire la mesure, construire l'image avec `docker build -f apps/api/Dockerfile .` depuis la racine
et le client avec `VITE_API_URL=http://127.0.0.1:18468 bun run build` dans
`apps/web`. Faire tourner une instance de l'API en mode production avec la base locale démarrée par `bun run db:start`.
Le relevé du 1er décembre utilisait l’ancienne pile Supabase locale.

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

| Service                        | Hypothèse et calcul                                                                                                                                                                                                                                                                                                                                     |   USD/mois |
| ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------: |
| Vercel                         | Hobby uniquement si le projet est éligible à l'usage personnel non commercial et qu'un seul compte suffit. À 10 000 chargements du build complet mesuré, environ 5,7 Go non compressés avant cache. [Tarifs](https://vercel.com/pricing)                                                                                                                |          0 |
| Railway                        | Hobby, un compte. À charge continue égale à l'essai, 0,107 Go × 10 USD + 0,020 vCPU × 20 USD + 5 Go sortants × 0,05 USD ≈ 1,72 USD. Le minimum de 5 USD couvre cette consommation. Les 5 Go arrondissent les corps transférés extrapolés sur 30 jours et n'incluent pas tous les octets protocolaires. [Tarifs](https://docs.railway.com/pricing/plans) |          5 |
| PostgreSQL/PostGIS             | Auto-hébergé sur un VPS Oracle. Mesurer le stockage, la mémoire et le coût des sauvegardes sur ce VPS.                                                                                                                                                                                                                                                  | À chiffrer |
| Atlas                          | Free (M0), à confirmer après mesure des documents et index, dans la limite de 512 Mo. [Tarifs](https://www.mongodb.com/pricing)                                                                                                                                                                                                                         |          0 |
| R2                             | Stockage Standard dans les 10 Go-mois, 1 million d'opérations de classe A et 10 millions de classe B inclus. La DVF mesurée représente 0,61 Go par copie avant silver et gold. Vérifier le total de tous les objets et versions, ainsi que le nombre d'opérations. [Tarifs](https://developers.cloudflare.com/r2/pricing/)                              |          0 |
| **Sous-total hors PostgreSQL** | **Il reste 45 USD sur le plafond de 50 USD pour la base et les éventuels dépassements.**                                                                                                                                                                                                                                                                |      **5** |

Avec un siège Vercel Pro, le sous-total hors base passe à 25 USD. Si Railway Pro est également nécessaire, ce sous-total atteint 40 USD. Ajouter le coût de PostgreSQL et des sauvegardes pour comparer chaque scénario au plafond de 50 USD.

Avant de confirmer un devis, relever les comptes et plans nécessaires, la
taille de la publication dans PostgreSQL, l'espace Atlas avec index, les octets
et opérations R2 par classe ainsi que CPU, mémoire et trafic Railway pour
l'API et le MCP. Comparer les relevés sur une période représentative aux
quotas et fixer des seuils d'alerte avant de retenir un scénario. L'éligibilité
Vercel Hobby et la marge réelle sous 50 USD restent à confirmer.
