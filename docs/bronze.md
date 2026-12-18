# Bronze : collecte des sources dans R2

Le bronze est la copie brute et versionnée des sources retenues dans
[LEM-12](https://linear.app/lemauvaiscoin/issue/LEM-12) : les fichiers tels
que les producteurs les publient, sans transformation. Les traitements
Databricks lisent le bronze pour produire le silver (Parquet nettoyé, dans R2)
puis le gold (indicateurs publiés dans PostgreSQL).

## Stockage

Bucket Cloudflare R2 `homepedia-data`, offre gratuite (10 Go).

| Préfixe                            | Contenu                                                       |
| ---------------------------------- | ------------------------------------------------------------- |
| `raw/<jeu>/<version>/<fichier>`    | Fichiers sources ; `.gz` ajouté quand le collecteur compresse |
| `raw/_manifests/<horodatage>.json` | Manifeste de chaque run, référence de la traçabilité          |
| `silver/`, `gold/`                 | Écrits par le pipeline ([pipeline.md](pipeline.md))           |

La version est celle du producteur quand elle existe (millésime, identifiant
de ressource), sinon la date `Last-Modified` du fichier, sinon le jour du run.
Une nouvelle publication crée donc une nouvelle clé sans écraser l'ancienne.

## Lancer une collecte

Le [tableau de bord administrateur](administration-collectes.md) donne accès
au suivi des collectes et aux relances par source.

Variables dans le `.env` à la racine du dépôt (ignoré par Git ; le créer avec
`cp .env.example .env`, Bastien transmet les valeurs) : `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` (token R2
`homepedia-collecteur`) et `MONGODB_URI`.

```sh
uv run --env-file .env scripts/ingestion/collect_files.py [source ...]   # fichiers de sources.json
uv run --env-file .env scripts/ingestion/collect_paged.py dpe georisques plu zonage
uv run --env-file .env scripts/ingestion/collect_paged.py --day 20261201 dpe:reg-11   # reprise d'une partition
uv run --env-file .env scripts/ingestion/sync_manifests.py              # rattrapage MongoDB
uv run scripts/ingestion/tests/test_readers.py                     # auto-test des lecteurs
```

- `collect_files.py` copie en flux, sans passer par le disque local, les sources
  qui tiennent en un fichier (`scripts/ingestion/sources.json`). Un fichier déjà
  présent avec la même taille est sauté : une relance ne reprend que le
  manquant ou l'échoué. Les téléchargements interrompus reprennent par
  requêtes `Range` ; la taille finale est comparée à celle annoncée.
- `collect_paged.py` collecte les sources servies par API : DPE ADEME (sous-ensemble
  de 25 colonnes, un fichier par région), zonage sismique et territoires à risque
  important d'inondation (TRI) de Géorisques par lots de 20 communes, règlements
  PLU et zonage du Géoportail de l'urbanisme.
  `dpe:<partition>`, `georisques:sismique`, `georisques:tri` et `zonage:<partition>`
  ne collectent qu'une partition.
  `--day` fixe le jour des clés datées : pour reprendre un autre jour un run
  interrompu, lui donner le jour du premier run.
- Chaque run écrit son manifeste dans R2 puis le copie dans MongoDB
  (`homepedia.manifests`, voir
  [ADR-0003](architecture/0003-mongodb-pour-la-tracabilite-et-les-documents.md)).
  Une panne de MongoDB ne fait pas échouer le run : relancer `sync_manifests.py`.

Sur un portable, garder la machine éveillée pendant un run (`caffeinate -i`
sur macOS, écran ouvert) : une mise en veille coupe le réseau et interrompt
les téléchargements.

## Périmètre au 1er décembre 2026

34 sources, téléchargées chez leur producteur ou chez son hébergeur. Les
adresses exactes sont dans `scripts/ingestion/sources.json` et `collect_paged.py`.

| Origine                        | Nombre | Sources                                                                                       | Accès                |
| ------------------------------ | ------ | --------------------------------------------------------------------------------------------- | -------------------- |
| data.gouv.fr (hébergeur)       | 10     | DVF, RNIC, LOVAC, loyers, délinquance, FINESS, Arcep fibre, eau potable, radon, trait de côte | Fichiers             |
| INSEE                          | 8      | Recensement (logement, population, emploi), Filosofi, SIDE (stocks, créations), BPE, COG      | API Melodi, fichiers |
| Ministère de l'Écologie (SDES) | 3      | Sitadel, RPLS, Corine Land Cover                                                              | API DiDo, fichiers   |
| Éducation nationale            | 3      | IPS écoles, IPS collèges, indicateurs des lycées                                              | Exports Opendatasoft |
| Géoportail de l'urbanisme      | 2      | Règlements PLU, zonage                                                                        | API paginée, WFS     |
| Géorisques                     | 2      | Gaspar, zonage sismique et TRI                                                                | Fichier, API paginée |
| Etalab (hors data.gouv.fr)     | 2      | BAN, contours administratifs                                                                  | Fichiers             |
| ADEME                          | 1      | DPE des logements existants                                                                   | API paginée          |
| ClimaScore / BRGM              | 1      | Retrait-gonflement des argiles (`rga`)                                                        | Fichier              |
| DREES                          | 1      | APL aux médecins généralistes                                                                 | Fichier              |
| Agence ORE                     | 1      | Consommation d'électricité et de gaz par commune                                              | Fichier              |

Choix assumés :

- PLU et zonage limités aux 101 préfectures et à l'échantillon LEM-5 ; la
  couverture nationale relève de
  [LEM-21](https://linear.app/lemauvaiscoin/issue/LEM-21).
- Cadastre reporté : environ 11,5 Go, au-delà de l'offre gratuite de R2.
- RNIC : seul l'extrait quotidien est conservé, les fichiers trimestriels
  sont redondants. L'extrait du 27 novembre 2026 a été collecté une fois et
  n'est pas dans `sources.json` : son adresse change chaque jour et chaque
  relance en ajouterait 413 Mo.

## Limites connues

- Melodi (INSEE) bloque ses gros fichiers vers 20 Mo ; la reprise par `Range`
  les termine, lentement (environ 250 Ko/s) : 30 secondes sans octet reçu
  déclenchent la reprise. Deux téléchargements Melodi
  simultanés se bloquent l'un l'autre : `collect_files.py` les fait un par un.
- Géorisques coupe au-delà de 4 appels simultanés : la collecte par lots de 20
  communes sur `zonage_sismique` et `gaspar/tri` prend moins de 2 minutes pour
  toute la France (contre > 2 h sur `resultats_rapport_risque` commune par commune).
- Les clés datées du jour (DPE, Géorisques, zonage) changent à chaque jour de
  run : reprendre un run interrompu avec `--day`, sinon il recommence sous une
  nouvelle version. Les exports sans date de publication (IPS, lycées) créent
  aussi une version par jour de run.
- Le manifeste est écrit à la fin du run : un run tué avant sa fin laisse des
  fichiers sans manifeste. Le relancer les inscrit comme `skipped`, sans
  SHA-256.
