# Pipeline : du bronze à la base

Le pipeline transforme le bronze de R2 ([bronze.md](bronze.md)) en silver
(données nettoyées) puis en gold (indicateurs), et publie le gold dans
PostgreSQL. Les traitements lourds tournent en Jobs Databricks
([ADR-0004](architecture/0004-traitements-en-jobs-databricks.md)) ; le
modèle d'arrivée est décrit dans
[ADR-0005](architecture/0005-modele-geographique-millesime.md).

Le chemin d'une donnée, de son éditeur jusqu'au site : la collecte
([bronze.md](bronze.md)) puis les étapes de cette page.

![Flux de données : éditeurs, collecte, R2, Job Databricks, PostgreSQL, API et site, avec la traçabilité dans MongoDB](flux-de-donnees.png)

## Chaîne

```
R2 raw/  ──load_geography.py──▶  R2 silver/cog/2025/codes.parquet ──┐
   │                             └─▶ territories, territory_code_aliases
   │                                                                ▼
   └────── submit_job.py <thème> (Job Databricks spark_job.py) ─────┤
                 ├─▶ R2 silver/<source>/<version>/silver.parquet
                 ├─▶ R2 gold/<thème>/<run>/gold.parquet
                 └─▶ MongoDB rejects (effectifs exclus par motif)
                                    │
                      publish_gold.py <thème> <clé gold>
                                    ▼
                 publications, datasets, <thème>_indicators
```

| Script                                            | Où il tourne | Rôle                                                                                                             |
| ------------------------------------------------- | ------------ | ---------------------------------------------------------------------------------------------------------------- |
| `scripts/transformation/load_geography.py`        | Poste local  | Codes de commune acceptés (courants, arrondissements, anciens) vers R2 ; territoires et alias vers la base       |
| `scripts/transformation/spark_job.py`             | Databricks   | Le Job de tous les thèmes : lit le bronze, exécute les requêtes du thème, écrit silver et gold                   |
| `scripts/transformation/registry.py`              | —            | Liste des thèmes ; leurs requêtes sont dans `sources/`, un module par source (`dvf.py`, `insee.py`, `lovac.py`…) |
| `scripts/transformation/submit_job.py`            | Poste local  | Dépose le Job et son plan, le soumet, copie les effectifs exclus dans MongoDB                                    |
| `scripts/transformation/publish_gold.py`          | Poste local  | Charge le gold dans la table du thème et bascule la publication                                                  |
| `scripts/transformation/validate_job.py`          | Poste local  | Rejoue le Job avec DuckDB et compare son gold à celui de Databricks                                              |
| `scripts/transformation/load_zoning.py`           | Poste local  | Charge les polygones du zonage d'urbanisme dans `urban_zones` (PostGIS)                                          |
| `scripts/transformation/load_plu_text.py`         | Poste local  | Texte des règlements PLU page par page, OCR des scans, passages par zone et thème, vers MongoDB `plu_corpus`     |
| `scripts/transformation/evaluate_plu_passages.py` | Poste local  | Note les passages et l'OCR publiés sur les échantillons annotés ; échoue sous les seuils de publication          |

## Thèmes

Un thème `x` a une source du bronze, deux requêtes (silver, gold) et une
table `x_indicators`. Les colonnes du gold sont celles de la table.

| Thème        | Source                              | Années              | Table                   |
| ------------ | ----------------------------------- | ------------------- | ----------------------- |
| `sales`      | DVF géolocalisée                    | 2021 à 2026         | `sales_indicators`      |
| `income`     | Filosofi (INSEE)                    | 2023                | `income_indicators`     |
| `population` | Recensement, population             | 2012, 2017, 2023    | `population_indicators` |
| `employment` | Recensement, emploi                 | 2012, 2017, 2023    | `employment_indicators` |
| `housing`    | Recensement, logement               | 2012, 2017, 2023    | `housing_indicators`    |
| `facilities` | Base permanente des équipements     | 2025                | `facilities_indicators` |
| `rents`      | Carte des loyers                    | 2025                | `rents_indicators`      |
| `risks`      | GASPAR (Géorisques)                 | extrait de 2026     | `risks_indicators`      |
| `energy`     | DPE des logements existants (ADEME) | juillet 2021 à 2026 | `energy_indicators`     |

Thèmes de la vague P1, sur cinq ans :

| Thème                | Source                                    | Années      | Table                           |
| -------------------- | ----------------------------------------- | ----------- | ------------------------------- |
| `businesses`         | Stocks d'établissements (INSEE)           | 2020 à 2024 | `businesses_indicators`         |
| `business_creations` | Créations d'entreprises (INSEE)           | 2021 à 2025 | `business_creations_indicators` |
| `vacancy`            | LOVAC, logements vacants du parc privé    | 2022 à 2026 | `vacancy_indicators`            |
| `consumption`        | Consommation d'électricité et de gaz, ORE | 2021 à 2025 | `consumption_indicators`        |
| `crime`              | Délinquance enregistrée (Intérieur)       | 2021 à 2025 | `crime_indicators`              |
| `primary_schools`    | IPS des écoles                            | 2022 à 2024 | `primary_schools_indicators`    |
| `middle_schools`     | IPS des collèges                          | 2023 à 2025 | `middle_schools_indicators`     |
| `medical_access`     | APL aux médecins généralistes (DREES)     | 2022 à 2024 | `medical_access_indicators`     |
| `fibre`              | Déploiements de la fibre (Arcep)          | T2 2026     | `fibre_indicators`              |
| `radon`              | Potentiel radon (IRSN)                    | zonage 2018 | `radon_indicators`              |
| `condominiums`       | Registre des copropriétés (RNIC)          | nov. 2026   | `condominiums_indicators`       |

Thèmes de la vague P2 :

| Thème            | Source                                          | Années           | Table                       |
| ---------------- | ----------------------------------------------- | ---------------- | --------------------------- |
| `construction`   | Sitadel, autorisations créant des logements     | 2021 à 2025      | `construction_indicators`   |
| `social_housing` | RPLS, logements sociaux                         | 1er janvier 2025 | `social_housing_indicators` |
| `high_schools`   | Résultats des lycées généraux et technologiques | 2021 à 2025      | `high_schools_indicators`   |
| `water`          | Contrôle sanitaire de l'eau distribuée          | 2025             | `water_indicators`          |
| `coastline`      | Communes du décret 2026-95 (trait de côte)      | 2026             | `coastline_indicators`      |
| `land_cover`     | CORINE Land Cover par commune                   | 2018             | `land_cover_indicators`     |

Sources restantes :

| Thème         | Source                                           | Années        | Table                    |
| ------------- | ------------------------------------------------ | ------------- | ------------------------ |
| `addresses`   | Base Adresse Nationale (BAN)                     | décembre 2026 | `addresses_indicators`   |
| `clay_risk`   | Retrait-gonflement des argiles (ClimaScore/BRGM) | 2026          | `clay_risk_indicators`   |
| `seismic_tri` | Zonage sismique et TRI (API Géorisques)          | 2026          | `seismic_tri_indicators` |

Deux sources ne sont pas des indicateurs et ne passent pas par le Job : le
[zonage d'urbanisme](#zonage-durbanisme-gpu) (polygones, dans PostGIS) et les
[règlements PLU](#règlements-plu-texte) (texte, dans MongoDB).

Une série annuelle est publiée sur ses cinq dernières années, la fenêtre des
ventes DVF : une ligne par commune et par an pèse environ 170 octets en base,
et la base gratuite est limitée à 500 Mo. Le silver garde toutes les années ;
élargir la fenêtre, c'est changer une année dans la requête gold.

Ajouter un thème : ses requêtes et son entrée dans `THEMES`, une migration
pour sa table et ses lignes de `sources` et `indicators`, un test dans
`scripts/transformation/tests/`, du nom du module de `sources/`
(`sources/dvf.py`, `tests/test_dvf.py`). `tests/helpers.py` exécute un thème
avec DuckDB sur de petites tables.

## Lancer

### Une fois par poste

1. **Secrets locaux** : `cp .env.example .env` à la racine, puis remplir
   `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `MONGODB_URI` et `DATABASE_URL`. Bastien les
   transmet ; ils ne vont jamais dans Git. `bun run setup` ne crée que les
   `.env` des applications.
2. **Databricks** : installer la
   [CLI Databricks](https://docs.databricks.com/aws/fr/dev-tools/cli/install),
   puis `databricks auth login --host <adresse du workspace> --profile homepedia`.
   Le jeton OAuth reste dans `~/.databrickscfg`. Le workspace est celui de
   Bastien (Free Edition) : lui demander l'adresse et une invitation.
3. **Secrets du Job** : le Job lit R2 avec le scope Databricks `homepedia`,
   clés `r2-access-key-id` et `r2-secret-access-key`. Il existe déjà dans le
   workspace partagé. Dans un autre workspace :

   ```sh
   databricks secrets create-scope homepedia --profile homepedia
   databricks secrets put-secret homepedia r2-access-key-id --profile homepedia
   databricks secrets put-secret homepedia r2-secret-access-key --profile homepedia
   ```

4. **Base locale** : `bun run db:start` ([database.md](database.md)).

### Un thème, de bout en bout

Dans cet ordre, depuis la racine du dépôt :

```sh
uv run --env-file .env scripts/transformation/load_geography.py                          # 1. territoires
uv run --env-file .env scripts/transformation/submit_job.py sales                          # 2. Job, affiche la clé gold
uv run --env-file .env scripts/transformation/validate_job.py sales gold/sales/<run>/gold.parquet    # 3. contrôle
uv run --env-file .env scripts/transformation/publish_gold.py sales gold/sales/<run>/gold.parquet    # 4. base
```

1. `load_geography.py` charge les territoires dans la base désignée par
   `DATABASE_URL` et écrit les codes de commune dans R2. À faire une fois par
   base, et après un changement de millésime. Sans lui, `publish_gold.py` ne trouve
   aucun territoire et s'arrête sans rien publier.
2. `submit_job.py <thème>` soumet le Job et attend sa fin, 60 minutes au plus. Sans
   argument, il liste les thèmes. Il affiche quatre lignes : les lignes du
   silver et sa clé, celles qui sont gardées, les lignes du gold et sa clé, et
   le nombre d'effectifs d'exclusion copiés dans MongoDB (`homepedia.rejects`).
   Le run se suit dans Databricks, « Job runs », sous le nom
   `homepedia-<thème>`.
3. `validate_job.py` rejoue le thème avec DuckDB et doit afficher zéro écart
   ([Vérifier](#vérifier)). Il télécharge le bronze du thème dans
   `.cache/pipeline/`. À faire après tout changement de requête ; inutile pour
   une simple relance.
4. `publish_gold.py` charge le gold dans `<thème>_indicators` et bascule la
   publication. Il refuse une clé gold d'un autre thème.

`DATABASE_URL` désigne la base à remplir. Le `.env` racine donne la base de
production du VPS : c'est la cible par défaut
([ADR-0006](architecture/0006-production-sur-le-vps.md), accès dans
[deployment.md](deployment.md#accès)). Pour essayer sur la base locale, exporter
la variable avant de lancer les scripts ; l'environnement du shell l'emporte
sur le fichier :

```sh
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55322/postgres   # base locale
```

Pour tous les thèmes, enchaîner `submit_job.py` puis `publish_gold.py` thème par thème :
il n'y a pas de commande globale.

### Quand ça échoue

- **Le Job échoue ou dépasse 60 minutes** : lire l'erreur dans Databricks
  (« Job runs »), corriger, relancer `submit_job.py`. Chaque étape se relance sans
  effet de bord : `load_geography.py` met à jour les territoires en place, le Job
  réécrit ses fichiers, `publish_gold.py` crée une nouvelle publication.
- **MongoDB ne répond pas** : `submit_job.py` a déjà affiché les clés silver et gold,
  le gold est utilisable. Seule la copie des effectifs exclus manque ;
  relancer `submit_job.py` pour la refaire.
- **`validate_job.py` affiche des écarts** : ne pas publier. Les deux moteurs ne
  lisent pas la requête de la même façon : corriger la requête, relancer le
  Job, comparer à nouveau.
- **Deux `submit_job.py` du même thème en même temps** se disputent le plan du Job
  dans le volume Databricks : en lancer un seul par thème.
- **Une collecte partielle** : le Job lit la dernière version du bronze. Une
  reprise de `collect_paged.py` un autre jour sans `--day` crée une version incomplète
  ([bronze.md](bronze.md)). `submit_job.py` s'arrête alors (« lacks N files ») quand
  il manque à cette version un fichier de la précédente : finir la collecte
  avec `--day <version>`. Une toute première version n'a rien à quoi être
  comparée.
- **Une collecte entre `submit_job.py` et `publish_gold.py`** ne fausse pas la
  traçabilité : `submit_job.py` note la clé bronze lue dans
  `gold/<thème>/<run>/bronze.json`, et `publish_gold.py` enregistre cette version.
  Un gold antérieur à ce fichier est enregistré avec la dernière version du
  bronze, avec un avertissement.

## Ventes (DVF)

Source : DVF géolocalisée, fichier unique de juillet 2021 à juin 2026.

### Silver : une ligne par mutation

Une vente est un `id_mutation`. Chaque mutation reçoit le premier motif
d'exclusion qui s'applique, dans cet ordre, ou reste comptée :

| Motif                       | Règle                                                                 |
| --------------------------- | --------------------------------------------------------------------- |
| `multi_commune`             | La mutation porte sur plusieurs communes                              |
| `out_of_cog`                | Code de commune absent du COG 2025 et de ses alias (`97127`, `97123`) |
| `not_a_sale`                | Nature autre que vente ou VEFA                                        |
| `multi_disposition`         | Plusieurs dispositions, donc plusieurs prix possibles                 |
| `missing_or_multiple_price` | Prix absent, ou plusieurs prix                                        |
| `symbolic_price`            | Prix inférieur à 1 000 €                                              |
| `ambiguous_repeat`          | Même logement répété sur la même nature de sol : un bien ou deux ?    |
| `multi_unit_or_mixed`       | Plusieurs logements, ou logement avec local professionnel             |
| `not_residential`           | Ni maison ni appartement (terrain, dépendance seule, local)           |
| `surface_out_of_range`      | Surface bâtie hors de 9 à 1 000 m²                                    |
| `price_m2_out_of_range`     | Prix au m² hors de 200 à 35 000 €                                     |

Un logement vendu avec ses dépendances reste un seul bien : le prix est celui
du lot, la surface celle du logement. Les répétitions d'un même logement par
nature de sol de sa parcelle sont repliées.

Les mutations d'un arrondissement de Paris, Lyon ou Marseille gardent leur
code d'arrondissement et sont aussi comptées dans leur commune. Un ancien
code de commune est rattaché à la commune qui le porte en 2025.

Sur 2025, le Job retrouve les effectifs de l'essai
[LEM-6](trials/lem-6-ventes-geographie.md) : 1 384 341 mutations, dont
457 360 ventes de maisons retenues, médiane de 2 166 €/m².

### Gold : indicateurs

Par territoire, année, type de logement (`Maison`, `Appartement`) et type de
vente (`Vente`, `VEFA`) :

| Indicateur        | Unité  | Formule                                 | Publié à partir de |
| ----------------- | ------ | --------------------------------------- | ------------------ |
| `sales_count`     | ventes | Nombre de mutations retenues            | 1 vente            |
| `median_price_m2` | €/m²   | Médiane de prix ÷ surface               | 5 ventes           |
| `q25_price_m2`    | €/m²   | Premier quartile                        | 15 ventes          |
| `q75_price_m2`    | €/m²   | Troisième quartile                      | 15 ventes          |
| `median_price`    | €      | Médiane du prix, dépendances comprises  | 5 ventes           |
| `median_surface`  | m²     | Médiane de la surface bâtie du logement | 5 ventes           |

Niveaux : `national`, `region`, `departement`, `commune`, `arrondissement`.
Chaque niveau est calculé depuis les mutations, jamais depuis les médianes du
niveau inférieur. Ces définitions sont aussi dans la table `indicators`.

Un territoire sans ligne n'a aucune vente retenue cette année-là. Le DVF ne
couvre pas la Moselle, le Bas-Rhin, le Haut-Rhin ni Mayotte (`57`, `67`,
`68`, `976`) : leur absence n'est pas un zéro.

### Rejets

Les mutations exclues restent dans le silver, avec leur motif. MongoDB
`rejects` reçoit un document par run, année et motif, avec l'effectif : des
millions de lignes rejetées ne tiendraient pas dans l'offre gratuite d'Atlas.

## Thèmes INSEE (Filosofi, recensement, BPE)

Sources : sept fichiers Melodi. Une ligne est une observation : un
territoire, une année, quelques dimensions et une valeur. L'INSEE publie
lui-même chaque niveau, donc rien n'est agrégé ici.

### Silver

La même requête pour les sept fichiers : elle garde les lignes de nos cinq
niveaux (`COM`, `ARM`, `DEP`, `REG` et `FRANCE` pour la France entière `F`),
écarte les autres zonages (EPCI, bassins de vie, unités urbaines) et type la
valeur. Les fichiers sont déjà en géographie 2025 : aucun code de commune
n'est hors COG ni converti (mesuré le 2 décembre 2026). Un code inconnu
serait exclu avec le motif `out_of_cog`.

### Gold

Une ligne par territoire et par année, une colonne par indicateur. Chaque
colonne est la valeur d'une case du fichier, lue telle quelle :

| Thème                | Indicateurs                                                                                         | Case lue                                                  |
| -------------------- | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| `income`             | Niveau de vie médian (€/an), taux de pauvreté (%)                                                   | Mesures `MED_SL` et `PR_MD60`                             |
| `population`         | Population, et sept tranches d'âge                                                                  | Les deux sexes, tranches sans recouvrement                |
| `employment`         | 15-64 ans : population, actifs, actifs occupés, chômeurs                                            | Les deux sexes, tous diplômes                             |
| `housing`            | Logements, résidences principales, secondaires, vacants, maisons, appartements, statut d'occupation | Mesure `DWELLINGS`, toutes les autres dimensions au total |
| `facilities`         | Équipements, et les sept domaines de la BPE                                                         | Totaux de domaine, jamais la somme des types              |
| `businesses`         | Unités légales, établissements, et les établissements de neuf secteurs d'activité                   | Mesures `LEGAL_UNIT` et `UNIT_LOC`                        |
| `business_creations` | Créations d'entreprises, dont entreprises individuelles, et créations d'établissements              | Mesures `BURE` et `UNIT_LOC_BURE`, toutes activités       |

Les définitions et unités sont dans la table `indicators`.

Trois états à ne pas confondre :

- **valeur vide** : secret statistique. Filosofi publie le niveau de vie
  médian de 30 794 communes sur 34 768, et le taux de pauvreté de 5 242 ;
- **pas de ligne** : territoire non couvert. Filosofi n'a pas les départements `971`,
  `972`, `973` et `976` (Guadeloupe, Martinique, Guyane, Mayotte) ni de
  niveau national (son total `FM` est la France métropolitaine) ; ces
  fichiers du recensement n'ont pas Mayotte ;
- **zéro** : vrai zéro. La BPE ne liste que ce qui existe, donc chaque
  territoire du COG reçoit sa ligne et un équipement absent vaut `0`. Les
  fichiers d'entreprises listent toutes les communes : `0` y est écrit.

Entreprises : l'INSEE regroupe quelques petites communes avec une voisine
(`OBS_STATUS` `K`, sept communes par an jusqu'en 2023, quatre en 2024) : leur
valeur est vide. La voisine porte le total des deux (`W` : `15141`, `85084`
et `60054` jusqu'en 2023, `15141` seule en 2024) : ce n'est pas son propre
compte, donc sa valeur est vide aussi. Le fichier des créations
croise activité et forme juridique sur 49 millions de lignes de commune : son
silver ne garde que les lignes toutes activités confondues. Un nombre
d'établissements par commune ne localise aucun commerce.

Les effectifs du recensement sont des estimations pondérées, donc non
entières : les arrondir à l'affichage. Les taux (chômage, vacance, part de
propriétaires) se calculent à la lecture depuis les effectifs.

### Publication

`publish_gold.py` charge les indicateurs d'un thème sous une nouvelle publication, retire la
précédente et publie la nouvelle dans une seule transaction. La publication
retirée est gardée jusqu'à la suivante. Pour revenir en arrière, rebasculer
les statuts dans une seule transaction (une seule publication `published`
par thème) :

```sql
begin;
update public.publications set status = 'withdrawn'
  where scope = 'sales' and status = 'published';
update public.publications set status = 'published'
  where id = <identifiant de la publication retirée>;
commit;
```

## Loyers (carte des loyers 2025)

Source : quatre fichiers, un par segment (appartements, appartements de 1 à
2 pièces, de 3 pièces et plus, maisons), une ligne par commune ou
arrondissement. Le loyer est un loyer d'annonce au m², charges comprises,
prédit par un modèle : pas un loyer signé.

- Silver : les quatre fichiers empilés, virgules décimales converties. Les
  fichiers sont en Windows-1252 : le Job les réécrit en UTF-8 à la copie.
- Gold : une ligne par territoire et segment, avec l'intervalle de
  prédiction, le nombre d'annonces de la commune et `estimated_on`, la zone
  qui fonde l'estimation (`commune`, `EPCI` ou `maille` de communes
  voisines). À afficher toujours : 30 029 communes sur 34 900 sont estimées
  sur une maille pour les appartements.

Un loyer ne se somme pas et ne se moyenne pas : aucun niveau au-dessus de la
commune, et un ancien code de commune serait exclu (`former_code`) plutôt que
fondu dans sa commune. Les fichiers de 2025 n'en contiennent aucun. 20
communes du COG n'ont pas de ligne : non couvertes.

## Risques (GASPAR)

Source : l'extrait national GASPAR de Géorisques, dont quatre tables sont
lues. Le silver les empile en enregistrements (registre, commune, procédure,
risque) ; le gold donne une ligne par commune du COG.

| Table       | Contenu                                      | Indicateurs                                                                                                                    |
| ----------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `catnat`    | Arrêtés de catastrophe naturelle depuis 1982 | Reconnaissances au total, pour inondation, sécheresse, mouvement de terrain ; année de la dernière                             |
| `pprn`      | Plans de prévention des risques naturels     | Plans opposables, dont inondation                                                                                              |
| `azi`       | Atlas des zones inondables                   | La commune figure dans un atlas                                                                                                |
| `ddrm_risq` | Risques majeurs retenus par la préfecture    | Sept risques en oui ou non : inondation, mouvement de terrain, séisme, feu de forêt, industriel, nucléaire, rupture de barrage |

Règles :

- une reconnaissance est un arrêté pour un péril : un arrêté qui couvre
  inondation et mouvement de terrain compte deux fois, une ligne répétée une
  seule ;
- un plan compte s'il est `Opposable` (approuvé ou appliqué par
  anticipation), pas s'il est seulement prescrit, abrogé ou annulé ;
- un ancien code de commune est compté dans la commune qui le porte en 2025
  (582 lignes de `catnat`) ;
- une commune absente d'une table n'y a aucun enregistrement : vrais zéros.

Exclusions du run du 2 décembre 2026 : 284 plans sans commune
(`missing_commune`) et 40 lignes de collectivités hors COG
(`out_of_cog` : Saint-Pierre-et-Miquelon, Saint-Barthélemy, Saint-Martin).

Tout est au niveau de la commune : un arrêté ou un plan nomme une commune,
jamais un arrondissement ni une parcelle. Ces indicateurs ne valent pas
exposition d'un terrain. Le zonage sismique, les territoires à risque
d'inondation (TRI) et le retrait-gonflement des argiles complètent ce socle
dans les thèmes `seismic_tri` (API Géorisques en lots de 20 communes) et
`clay_risk` (CSV communal 2026 des bâtiments exposés au RGA).

## Logements vacants (LOVAC)

Source : le fichier communal LOVAC du Cerema, une ligne par commune ou
arrondissement, trois colonnes par millésime de 2020 à 2026 : logements du
parc privé, logements vacants, logements vacants depuis plus de deux ans. Le
millésime N décrit le 1er janvier N−1. Le fichier est en Windows-1252 et en
géographie 2026.

- Silver : une ligne par territoire et millésime. `s`, le secret statistique,
  devient une valeur vide ; `0` reste un zéro, sauf pour une commune rétablie
  après la date que décrit le millésime (ci-dessous).
- Gold : les lignes retenues, plus Paris, Lyon et Marseille, que le fichier
  ne donne que par arrondissement : la commune est la somme de ses
  arrondissements, vide si l'un d'eux est secret.

Limites à afficher :

- le secret est fréquent : en 2025, les logements vacants sont vides pour
  9 395 communes et le parc privé pour 18 321. Aucun niveau au-dessus de la
  commune : la somme serait trop basse ;
- le millésime 2026 n'a pas encore de parc privé, donc pas de taux de vacance ;
- le nombre de logements vacants chute en 2025 (2,3 millions contre 3,6) : la
  source fiscale a changé, pas le parc ;
- géographie 2026 : six communes du COG 2025 fusionnées au 1er janvier 2026
  n'ont pas de ligne (`09304`, `29083`, `29084`, `55050`, `55239`, `55307`),
  et la commune qui les a absorbées les compte ;
- `97127` (Saint-Martin) est hors COG : exclue, `out_of_cog` ;
- une commune rétablie n'existait pas aux millésimes d'avant : le fichier lui
  donne alors trois zéros, publiés vides. Sept communes : `60694`, `85165`,
  `85212` (rétablies en 2024), `15031`, `15035`, `15047`, `15171` (en 2025).
  La date vient des mouvements du COG (`restored_on` dans `codes.parquet`).

## Consommation d'électricité et de gaz (Agence ORE)

Source : un fichier de 2011 à 2025, une ligne par opérateur, énergie, année,
commune et secteur (3 787 334 lignes).

- Silver : toutes les lignes, typées, la commune résolue dans le COG.
- Gold : le secteur résidentiel par commune et par an, opérateurs sommés :
  nombre de sites et MWh, pour l'électricité et pour le gaz.
  Le résidentiel est la catégorie de consommation `RES`, pas le grand
  secteur : une ligne de gaz (Saint-Pierre-en-Auge, 2022) a la catégorie `RES`
  et un secteur inconnu.

Règles :

- un opérateur cache une maille qui a trop peu de sites : la ligne n'a pas de
  valeur et compte les mailles cachées. Le gold somme ce qui est publié et
  garde ce compte (`*_withheld_cells`) : au-dessus de zéro, la consommation
  affichée est un minimum ;
- trois états par énergie : colonnes toutes vides, la commune n'est pas
  desservie (le gaz dans environ 25 300 communes) ; sites et MWh vides avec des
  mailles cachées, desservie mais secrète ; sinon la valeur ;
- avant 2018, Paris, Lyon et Marseille sont donnés par arrondissement et les
  secteurs sont découpés autrement : seules 2021 à 2025 sont publiées, à la
  commune. Aucun niveau au-dessus : les mailles cachées manqueraient à la
  somme ;
- un ancien code de commune serait compté dans la commune qui le porte en
  2025 ; il n'y en a aucun depuis 2018.

Une consommation suit la météo de l'année : comparer deux communes la même
année, pas deux années entre elles sans correction climatique.

## Délinquance enregistrée

Source : la base communale du ministère de l'Intérieur, une ligne par commune
ou arrondissement, année (2016 à 2025) et indicateur : 5 238 000 lignes, 15
indicateurs. Les faits sont comptés dans la commune où ils ont eu lieu. Aucun
code hors COG ni ancien code.

- Silver : toutes les lignes, typées.
- Gold : une ligne par territoire et par an de 2021 à 2025, une colonne par
  indicateur, plus la population et le nombre de logements qui servent aux
  taux, calculés à la lecture.

Le ministère rapporte les cambriolages de logement au nombre de logements
(`dwellings`), pas à la population : à Ambérieu-en-Bugey en 2025, 4,14 pour
mille logements, contre 2,07 pour mille habitants. Les autres indicateurs se
rapportent à la population.

Trois états : un nombre trop faible n'est pas diffusé (`ndiff`), la valeur est
vide ; `0` est un vrai zéro ; toutes les communes ont leur ligne. En 2025,
près de la moitié des valeurs sont vides, et 9 indicateurs sur 15 à Salers.
Aucun niveau au-dessus de la commune : les valeurs non diffusées manqueraient
à la somme.

À afficher : ce sont des faits **enregistrés** par la police et la
gendarmerie, pas la délinquance subie ; les indicateurs n'ont pas la même
unité (victimes, infractions, véhicules, mis en cause) ; ceux sur les
stupéfiants mesurent aussi l'activité des services.

## Écoles et collèges (IPS)

Sources : deux fichiers de l'Éducation nationale, une ligne par établissement
et par rentrée, avec son indice de position sociale (IPS). Écoles : rentrées
2022 à 2024 ; collèges : 2023 à 2025. Établissements publics et privés sous
contrat seulement.

- Silver : une ligne par établissement et rentrée. `NS` (non significatif)
  devient un IPS vide.
- Gold : par commune ou arrondissement, le nombre d'établissements, dont
  publics, dont avec IPS, et l'IPS moyen, le plus bas et le plus haut.

Règles : un établissement d'un arrondissement compte aussi dans sa commune ;
un ancien code de commune est rattaché à la commune qui le porte en 2025 (169
lignes d'écoles, 11 de collèges) ; les collectivités d'outre-mer hors COG
sont exclues (`out_of_cog`, 33 lignes d'écoles et 106 de collèges). `year`
est l'année où la rentrée commence.

Limites à afficher : la moyenne est celle des établissements, sans
pondération par les effectifs, que les fichiers ne donnent pas ; une commune
sans ligne n'a aucun établissement dans le fichier, ce qui n'exclut pas une
école hors contrat. Aucun niveau au-dessus de la commune.

## Accès aux médecins généralistes (APL)

Source : le classeur Excel de la DREES, une feuille par année de 2022 à 2024,
une ligne par commune ou arrondissement. Le Job convertit chaque feuille en
CSV. L'APL est un nombre de consultations accessibles par an et par habitant.

- Silver : les trois feuilles empilées, typées.
- Gold : les communes et arrondissements, puis Paris, Lyon, Marseille, les
  départements et les régions, calculés par la moyenne que prescrit la
  DREES : pondérée par la population standardisée.

Règles : un ancien code de commune (81 en 2022, 68 en 2023) est fondu dans la
commune qui le porte par la même moyenne pondérée ; `0` est un vrai zéro (523
communes en 2024) ; Mayotte est absente du fichier, donc pas de ligne
nationale, qui ne serait pas la France.

Communes rétablies :

- une ligne sans habitant est une commune rétablie après l'année de la
  feuille (`60694`, `85165`, `85212` en 2023) : exclue, `no_population` ;
- le fichier n'a pas `15031`, `15035`, `15047` ni `15171`, rétablies en
  2025 : pas de ligne ;
- `15141` y est encore la commune fusionnée : sa ligne couvre aussi ces
  quatre communes. De même `85084` en 2022 et 2023, et `60054` en 2022 et 2023. La source ne permet pas de les séparer.

## Fibre optique (Arcep)

Source : le shapefile des déploiements par commune du 2ᵉ trimestre 2026, dont
le Job ne lit que la table attributaire (`.dbf`, en Latin-1), convertie en
CSV. Une ligne par commune ou arrondissement.

- Silver : une ligne par territoire. Deux collectivités hors COG sont
  exclues (`97701`, `97801`).
- Gold : locaux et locaux raccordables à la fibre, à tous les niveaux, sommés
  depuis les communes.

Le taux de couverture se calcule à la lecture : la colonne `couv` du fichier
est une classe, pas un taux. Le nombre de locaux est une estimation de
l'Arcep, non entière pour 3 341 communes : la somme est arrondie, pas chaque
ligne.

## Radon

Source : le zonage de l'IRSN (arrêté du 27 juin 2018), une ligne par commune
ou arrondissement et sa classe de 1 à 3.

- Silver : une ligne par ligne du fichier, le code de commune complété à
  cinq caractères (le fichier écrit `9313` pour `09313`).
- Gold : la classe de chaque territoire retrouvé dans le COG 2025.

Une classe ne se somme pas : un ancien code de commune est exclu
(`former_code`, 1 014 lignes) plutôt que fondu, et aucun autre niveau n'est
calculé. 166 lignes de collectivités hors COG sont exclues. 34 912
territoires ont une classe ; les communes créées depuis sous un nouveau code,
et Paris, Lyon et Marseille, zonées par arrondissement, n'ont pas de ligne.

Le fichier donne à Sada (Mayotte) le code de sa voisine Chiconi, `97605` :
le silver lui rend le sien, `97616`, sinon Sada n'aurait aucune ligne.

Contradiction relevée par [LEM-12](trials/lem-12-synthese.md) sur Lyon,
levée le 2 décembre 2026 : l'API Géorisques donne, comme le fichier, la classe
1 au 1er arrondissement (`69381`) et la classe 3 au 9e (`69389`), le seul des
neuf. Le rapport de risques, lui, affiche le statut de la commune entière
(« important »), même demandé pour le 1er : les deux ne se contredisent pas,
ils ne parlent pas du même territoire.

## Copropriétés (RNIC)

Source : l'extrait quotidien du registre national du 27 novembre 2026, une
ligne par copropriété immatriculée (658 085 lignes). Il a été collecté une
fois et n'est pas dans `sources.json` ([bronze.md](bronze.md)) : le thème
nomme sa clé R2.

Chaque ligne reçoit le premier motif d'exclusion qui s'applique, ou reste
comptée :

| Motif             | Règle                                   | Effectif |
| ----------------- | --------------------------------------- | -------- |
| `duplicate`       | Immatriculation répétée à l'identique   | 8 254    |
| `missing_commune` | Aucun code de commune                   | 43       |
| `out_of_cog`      | Code absent du COG 2025 et de ses alias | 463      |
| retenues          |                                         | 649 325  |

Gold, à tous les niveaux, compté depuis les immatriculations : copropriétés,
lots d'habitation, copropriétés de 50 logements et plus, construites avant
1949, sans mandat de syndic en cours (« Pas de mandat en cours » ou un mandat
expiré, même avec un successeur déclaré : dans les deux cas aucun syndic n'a
de mandat valide au registre). Une commune du COG sans immatriculation
reçoit sa ligne à zéro (21 526 communes). Un ancien code est compté dans la
commune qui le porte en 2025, une copropriété d'un arrondissement aussi dans
sa commune.

Limites à afficher : l'immatriculation est obligatoire mais déclarative,
donc une copropriété non immatriculée manque ; la période de construction
n'est pas renseignée pour près d'un quart des lignes ; « sans mandat en
cours » décrit ce qui est déclaré au registre (278 228 copropriétés), pas
forcément une copropriété sans syndic.

## Permis de construire (Sitadel)

Source : le fichier Sitadel des autorisations d'urbanisme qui créent des
logements, une ligne par autorisation depuis 2013 (1 950 492 lignes), avec son
état : 2 autorisée, 4 annulée, 5 commencée, 6 terminée.

- Silver : une ligne par autorisation. Exclusions : `out_of_cog` (15 lignes),
  puis `cancelled`, les autorisations annulées (111 260).
- Gold : par commune, département, région et France, et par année
  d'autorisation de 2021 à 2025 : autorisations, logements autorisés, dont
  individuels et collectifs, et logements dont le chantier est déclaré
  commencé ou terminé.

Règles : un ancien code de commune est compté dans la commune qui le porte en
2025 (15 804 lignes) ; une commune sans autorisation une année reçoit sa
ligne à zéro, le fichier étant exhaustif ; un même numéro sous deux types
d'autorisation (permis et déclaration préalable) fait deux autorisations.
Sitadel ne donne pas l'arrondissement.

Limites à afficher : une autorisation n'est pas un logement construit ; les
ouvertures de chantier sont déclarées par le titulaire, tard ou jamais, donc
`started_dwellings` est un minimum, surtout pour les années récentes. La
surface habitable n'est pas publiée : elle vaut `0` dans beaucoup de lignes
qui créent pourtant des logements.

## Logements sociaux (RPLS)

Source : le répertoire des logements locatifs des bailleurs sociaux au
1er janvier 2025, une ligne par logement (5 416 826 lignes). Aucun code hors
COG ni ancien code.

- Silver : une ligne par logement.
- Gold, à tous les niveaux : logements sociaux, dont individuels, en quartier
  prioritaire, construits depuis 2015, avec une étiquette énergie, et classés
  E, F ou G.

Le répertoire est exhaustif : une commune du COG sans logement social reçoit
sa ligne à zéro (18 074 communes). Un logement d'un arrondissement compte
aussi dans sa commune. L'étiquette énergie manque pour 657 670 logements, et
presque partout à La Réunion : le nombre classé E, F ou G se rapporte aux
logements avec étiquette, pas au parc. La part du parc social se calcule à la
lecture avec les logements du recensement.

## Lycées (résultats et valeur ajoutée)

Source : les indicateurs de résultat des lycées généraux et technologiques,
une ligne par lycée et par session du baccalauréat depuis 2012.

- Silver : une ligne par lycée et session.
- Gold : par commune ou arrondissement et par session de 2021 à 2025, les
  lycées, dont publics, les candidats présents, le taux de réussite et sa
  valeur ajoutée, pondérés par les candidats.

La valeur ajoutée est l'écart entre le taux de réussite et celui attendu
compte tenu des élèves accueillis : `0` est une vraie valeur, « conforme à
l'attendu » ; vide, elle n'est pas publiée pour ce lycée. Seules les communes
qui ont un lycée ont une ligne (1 102 communes en 2025). Un lycée d'un
arrondissement compte aussi dans sa commune. Aucun niveau au-dessus.

## Eau potable (contrôle sanitaire)

Source : l'archive 2025 du contrôle sanitaire de l'eau distribuée, dont deux
fichiers sont lus : les prélèvements faits sur chaque réseau de distribution,
avec leur conclusion, et les réseaux qui desservent chaque commune. Le
troisième, une ligne par mesure (2 Go), n'est pas lu : une mesure sous la
limite de détection y vaut `0`, un faux zéro.

- Silver : une ligne par commune, réseau et prélèvement (1 628 018 lignes).
- Gold : par commune, ses réseaux, leurs prélèvements de l'année, et ceux qui
  ne respectent pas une limite de qualité bactériologique ou
  physico-chimique, ou qui relèvent d'une dérogation.

Règles : un prélèvement décrit un réseau, pas une commune. Une commune reçoit
les prélèvements de tous les réseaux qui la desservent, faits chez elle ou
ailleurs, et un réseau compte dans chacune de ses communes : aucun niveau
au-dessus de la commune, la somme compterait un prélèvement plusieurs fois.
Un prélèvement fait sur un réseau amont figure sous chaque réseau qu'il
alimente, avec la même référence (`referenceprel`) : une commune desservie par
plusieurs de ces réseaux le compte une fois. Sans cette règle, Marseille
compterait 10 786 prélèvements au lieu de 1 517. Paris est desservi par quatre réseaux par quartiers, non rattachés aux
arrondissements. Un ancien code de commune rejoint la commune qui le porte.

Codes de conclusion, d'après la documentation de l'éditeur
(`eau-distrib-documentation.pdf`) : `C` conforme, `N` non conforme, `D`
conforme dans le cadre d'une dérogation, `S` sans objet, aucun paramètre de
ce type n'ayant été mesuré.

## Trait de côte

Source : la liste des communes du décret 2026-95, qui doivent adapter leur
urbanisme au recul du trait de côte : 371 communes, toutes dans le COG 2025.

Gold : une ligne par commune du COG, inscrite ou non, avec l'année du premier
décret qui l'a inscrite (2022, 2023, 2024 ou 2026). Une commune non inscrite
vaut « non » : la liste est fermée. Elle ne mesure pas le recul.

## Occupation du sol (CORINE Land Cover)

Source : les surfaces par commune et par grand poste d'occupation du sol,
un fichier pour la métropole et un pour les départements d'outre-mer, dans
les communes du 1er janvier 2016. Dernier millésime : 2018.

- Silver : les lignes de tous les millésimes (1990 à 2018, versions révisées
  comprises).
- Gold : 2018, par commune, département, région et France : hectares
  artificialisés, agricoles, de forêts et milieux semi-naturels, de zones
  humides et de surfaces en eau.

Une commune fusionnée depuis 2016 est sommée dans la commune qui la porte en
2025 (1 015 codes). Trois communes rétablies depuis n'ont pas de ligne :
`76601` (sa surface est dans `76676`), `85165` et `85212` (dans `85084`). La
source ne permet pas de les séparer. CORINE ne voit pas un objet de moins de
25 ha : le bâti diffus est sous-estimé.

Le fichier d'outre-mer a un poste 9, « pas de donnée » : 7,5 millions d'ha
de la Guyane en 2018, 90 % du département. Une commune qui a des hectares
dans ce poste est exclue (`not_covered`, 18 communes de Guyane en 2018), et non
publiée à 0 ha. Un niveau qui la contient n'est pas publié non plus : ni la
Guyane, ni sa région, ni la France. Ses sommes omettraient la surface sans
donnée. Un poste 9 négatif (`97405` en 2018) est une erreur de la source :
la commune est gardée.

## Adresses (BAN)

Source : le fichier national de la Base Adresse Nationale, une ligne par
position d'adresse : 26 127 247 lignes, dont 30 369 adresses données deux fois.

- Silver : une ligne par voie d'une commune (2 201 926), ses adresses comptées
  une fois et celles que la commune a certifiées. Quinze collectivités hors COG
  sont exclues (4 504 voies).
- Gold : adresses, voies et adresses certifiées à tous les niveaux, sommées
  depuis les communes.

Une voie n'a pas d'identifiant propre dans un cinquième des lignes
(`id_fantoir` vide) : elle est lue dans l'identifiant de l'adresse,
`<commune>_<voie>_<numéro>`. Une voie à cheval sur deux arrondissements de
Paris, Lyon ou Marseille compte dans chacun, donc deux fois dans sa commune.
La part d'adresses certifiées (75 % en France) se calcule à la lecture.

## Zonage d'urbanisme (GPU)

Source : la couche `zone_urba` du Géoportail de l'urbanisme, un fichier
GeoJSON par plan. Périmètre du bronze : les 104 PLU et PLUi des préfectures et
de l'échantillon LEM-5, soit 1 820 communes.

```sh
uv run --env-file .env scripts/transformation/load_zoning.py   # avec DATABASE_URL, après load_geography.py
```

`load_zoning.py` charge une ligne par zone dans `urban_zones` : plan, libellé,
type (`U`, `AUc`, `AUs`, `A`, `Ah`, `N`, `Nh`), date de validation et
polygone. Ce ne sont pas des indicateurs : pas de Job Databricks, pas de
silver ni de gold. PostGIS répare les polygones invalides et rattache chaque
zone à la commune qui contient un de ses points.

Chargement du 2 décembre 2026 : 106 160 zones, 7 écartées (sans surface),
191 sans commune (en mer ou hors contour). La table pèse 305 Mo. Une
transaction remplace le zonage publié ; l'ancien est supprimé, pas gardé, à
cause de sa taille.

## Règlements PLU (texte)

Source : les 206 PDF des mêmes 104 plans dont le nom contient « reglement »
(`raw/gpu-reglements/`) : 117 règlements écrits de PLU et 89 annexes. Méthode et niveau de détail retenus par
[LEM-5](trials/lem-5-urbanisme.md) et [LEM-12](trials/lem-12-synthese.md) ;
publication par [LEM-22](https://linear.app/lemauvaiscoin/issue/LEM-22).

```sh
brew install tesseract                     # une fois
mkdir -p .cache/tessdata && for model in fra osd; do
  curl -sSfL -o .cache/tessdata/$model.traineddata \
    https://github.com/tesseract-ocr/tessdata_best/raw/main/$model.traineddata
done
uv run --env-file .env scripts/transformation/load_plu_text.py          # MONGODB_URI et DATABASE_URL
uv run --env-file .env scripts/transformation/evaluate_plu_passages.py  # avant d'annoncer
```

### Corpus et méthode

`load_plu_text.py` enchaîne trois étapes, chacune relançable sans effet de
bord :

1. **Texte** : un document par page dans MongoDB `homepedia.plu_corpus`, avec
   le texte de la couche texte (PyMuPDF). Une page de moins de 20 caractères
   est marquée `scanned: true`.
2. **OCR** : chaque page scannée est lue par Tesseract en français
   (`tessdata_best`), à 300 dpi, en `--psm 1` : Tesseract détecte et corrige
   l'orientation quand il en est sûr. Une page déjà lue est sautée.
3. **Passages** : chaque règlement de PLU est découpé, dans l'ordre des
   pages (`plu_passages.py`). Le thème vient des mots-clés des titres (règles
   de LEM-5). La zone vient des titres d'article et des en-têtes
   (`ARTICLE UA 10`, `Zone URm 1`, `UG.3.2`, `Règlement zone Uj`, un code seul
   en en-tête de page). Une page de sommaire n'a pas de passage.

**Règlement ou annexe.** Le règlement écrit d'un PLU suit le nom du standard
CNIG, `<code>_reglement[_<partie>]_<date>[_<secteur>].pdf` : `kind: "plu"`.
Tout autre fichier est une annexe, `kind: "annex"` : règlement de plan de
prévention des risques, d'aire patrimoniale (AVAP, PSMV), de publicité, d'eau,
d'assainissement, de déchets ou de voirie. Une annexe garde son texte et sa
lecture OCR, mais n'est pas découpée : elle n'a pas la structure en zones d'un
PLU, et l'API ne la sert pas comme passage de règlement.

**Zones validées par le zonage.** Un code lu dans un titre n'est une zone que
si le zonage publié du plan (`urban_zones`, d'où `DATABASE_URL`) la connaît :
un libellé (`UA1`), ou la zone dont il est un secteur (`UA`, `U`). La zone
prend l'écriture du zonage (`IAUX.zaa` pour `IAUXZAA` dans le texte). Une
phrase qui cite une zone (« Dans la zone UA… ») et un titre qui en liste
plusieurs (« zone UB1, UB2 ») ne changent pas la zone en cours. Sans zonage
publié pour le plan, tout code de la forme d'une zone est gardé.

### Structure publiée

Un passage est une suite de lignes d'une page sous la même zone et le même
thème : `{zone, theme, start, end}`, où `start` et `end` découpent le texte de
la page. Le texte n'est stocké qu'une fois, dans la page.

| Champ de la page  | Contenu                                                                     |
| ----------------- | --------------------------------------------------------------------------- |
| `plan`, `version` | Partition et identifiant du document sur le Géoportail de l'Urbanisme       |
| `file`, `page`    | Fichier PDF et numéro de page (à partir de 1) : la citation                 |
| `kind`            | `plu` pour le règlement écrit du plan, `annex` pour un autre règlement      |
| `text`, `scanned` | Texte de la page ; `scanned` si elle n'a pas de couche texte                |
| `passages`        | Passages de la page ; vide pour une annexe                                  |
| `method.text`     | Version de PyMuPDF                                                          |
| `method.ocr`      | Version de Tesseract, modèle, résolution et mode, pour une page lue par OCR |
| `method.passages` | Version des règles de découpage (`VERSION` dans `plu_passages.py`)          |

Zones : un libellé du zonage du plan ou la zone de ses secteurs (`UA`,
`UCe1`), ou `general` pour les dispositions communes et pour un règlement dont
la mise en page n'a pas été lue. Thèmes : `stationnement`, `emprise`, `hauteur`,
`implantation`, `destination`, `paysage`, `aspect`, `desserte`, `autre`.
Modifier les règles demande d'incrémenter `VERSION` : le script redécoupe
alors chaque règlement.

Aucun champ chiffré (hauteur maximale, emprise) n'est publié : LEM-5 trouvait
37 % de faux nombres en `test`.

### Évaluation et règles de publication

`evaluate_plu_passages.py` lit ce que MongoDB contient, pas un nouveau
découpage :

- **passages** : l'échantillon annoté de LEM-5 (`dev` et `test`, une ligne
  tirée au hasard avec sa zone et son thème attendus), sur les six règlements
  annotés, tous présents dans le corpus. Une zone trouvée dans un secteur de
  la zone attendue (`UB6` pour `UB`) compte comme juste ;
- **zones sur tout le corpus** : la part des règlements de PLU de 20 pages ou
  plus où aucune zone n'a été trouvée. L'échantillon ne couvre que six
  règlements : il ne voit pas un règlement dont les titres ne sont pas lus ;
- **OCR** : `scripts/transformation/plu_ocr_annotations.csv`, une phrase par
  page scannée, transcrite depuis l'image de la page. Dix pages de dix
  fichiers différents, tirées au hasard (graine 22) parmi celles qui portent
  du texte. Annotées par un agent, comme celles de LEM-5.

| Mesure (`test`)               | Résultat    | Seuil de publication |
| ----------------------------- | ----------- | -------------------- |
| Zone juste                    | 34/35       | 90 % au moins        |
| Thème, précision (macro)      | 83 %        | 75 % au moins        |
| Thème, rappel (macro)         | 81 %        | 75 % au moins        |
| Règlements sans aucune zone   | 2/107 (2 %) | 10 % au plus         |
| OCR, mots retrouvés (moyenne) | 99 %        | 80 % au moins        |

Avec les seules règles de LEM-5 (`lem-5-rules-1`), 30 règlements sur 119
n'avaient presque aucune zone et 26 % des passages étaient hors zone, sans que
l'échantillon le montre ; des mots étaient pris pour des zones (`URBAINES`,
`NATURELLE`). Avec le zonage (`lem-22-rules-2`) : 8 % des passages hors zone,
aucune zone inconnue du zonage. Restent sans zone le PSMV de Nancy
(`245400676_reglement_20221122.pdf`, pas de zones) et
`247200132_reglement_20260528.pdf`, dont le zonage écrit ses libellés avec des
espaces (`1 AU ECO 1`).

Le script sort en erreur sous un seuil : un changement de règles ou de modèle
ne se publie pas tant qu'il ne passe pas. Ce que l'API montre en conséquence :

- le thème est indicatif, bon pour chercher, pas pour décider ;
- la zone est juste quand elle est donnée, mais un passage `general` peut
  appartenir à une zone que les titres n'ont pas permis de lire ;
- un passage lu par OCR porte `text_source: "ocr"` : relire la page du PDF
  avant de le citer ;
- chaque passage renvoie à la page du PDF sur le Géoportail de l'Urbanisme.

### Couverture

Au 3 décembre 2026 : 104 plans, chacun avec au moins un règlement de PLU.

| Type      | Fichiers | Pages  | dont scannées, lues par OCR |
| --------- | -------- | ------ | --------------------------- |
| Règlement | 117      | 37 284 | 1 161                       |
| Annexe    | 89       | 3 955  | 1 670                       |

Les règlements sont découpés en 74 334 passages (`lem-22-rules-2`). 300 pages
scannées restent vides après OCR : planches de plans ou pages blanches.
`plu_corpus` occupe 101 Mo de données et 265 Mo d'index, soit environ 366 Mo
sur les 512 Mo de l'offre gratuite Atlas : l'index texte en prend l'essentiel.
`GET /v1/urban-planning/coverage` donne ces chiffres à jour, pour la France ou
pour une commune.

### Interroger

`GET /v1/urban-planning/passages` cherche les passages des règlements qui
s'appliquent à une commune (zone, thème, recherche plein texte) et
`GET /v1/urban-planning/coverage` donne la couverture, pour la France ou une
commune ([api-contract.md](api-contract.md#urbanisme)). Une commune est
rattachée aux règlements des plans qui la zonent (`urban_zones`, ci-dessus).
L'affichage dans l'interface est suivi dans
[LEM-45](https://linear.app/lemauvaiscoin/issue/LEM-45).

## Énergie (DPE)

Source : DPE des logements existants de l'ADEME, un fichier par région, une
ligne par diagnostic établi depuis juillet 2021 (16 091 381 lignes).

### Silver : une ligne par diagnostic

Chaque diagnostic reçoit le premier motif d'exclusion qui s'applique, ou
reste compté :

| Motif             | Règle                                                           | Effectif   |
| ----------------- | --------------------------------------------------------------- | ---------- |
| `replaced`        | Un diagnostic plus récent le remplace                           | 114        |
| `whole_building`  | DPE d'un immeuble entier : ses appartements ont déjà leur ligne | 422 884    |
| `missing_commune` | Adresse non rattachée à une commune par la BAN                  | 513 624    |
| `out_of_cog`      | Code de commune absent du COG 2025 et de ses alias              | 63         |
| retenus           |                                                                 | 15 154 695 |

La BAN écrit une ancienne commune `old 50602` : le préfixe est retiré et le
code rattaché à la commune qui le porte en 2025. Un diagnostic d'un
arrondissement est aussi compté dans sa commune.

### Gold

Par territoire et type de logement (`Maison`, `Appartement`) : nombre de
diagnostics, nombre par étiquette de A à G, et consommation médiane d'énergie
primaire en kWh/m²/an, publiée à partir de 5 diagnostics. Chaque niveau est
calculé depuis les diagnostics.

Deux limites à afficher :

- c'est le **parc diagnostiqué**, pas tout le parc : un DPE est fait à la
  vente ou à la location, donc les logements qui changent de main sont
  surreprésentés ;
- un logement diagnostiqué deux fois depuis 2021 compte deux fois, sauf si le
  second diagnostic déclare remplacer le premier.

`year` vaut l'année de l'extrait : les effectifs cumulent tous les
diagnostics depuis juillet 2021.

## Vérifier

```sh
bun run test:scripts                                         # tous les auto-tests de scripts/
uv run scripts/transformation/tests/test_load_geography.py   # résolution des anciens codes
uv run scripts/transformation/tests/test_dvf.py              # un cas par règle, résultats connus
uv run scripts/transformation/tests/test_insee.py            # chaque thème INSEE, cases à ne pas compter
uv run scripts/transformation/tests/test_dpe.py              # DPE, un cas par règle
uv run scripts/transformation/tests/test_spark_job.py        # lecteurs de classeurs et de tables dBASE
```

Chaque module de `scripts/transformation/sources/` a son auto-test du même
nom : `test_rent_map.py` et `test_gaspar.py` (loyers et risques, codes anciens
et hors COG), `test_lovac.py` et `test_ore.py` (secret et sommes),
`test_crime.py`, `test_schools.py`, `test_apl.py`, `test_arcep.py`,
`test_radon.py`, `test_rnic.py`, `test_sitadel.py`, `test_rpls.py`,
`test_drinking_water.py`, `test_coastline.py`, `test_corine.py` et
`test_ban.py`.

Les requêtes du Job sont du SQL que Spark et DuckDB exécutent tous les deux :
les tests les rejouent sur de petits exemples sans cluster. `bun run check`
les lance.

Ces tests ne remplacent pas la comparaison avec Databricks : les deux moteurs
diffèrent sur des détails (une apostrophe doublée dans un littéral n'est pas
lue de la même façon). Après un changement de requête, relancer le Job puis :

```sh
uv run --env-file .env scripts/transformation/validate_job.py sales gold/sales/<run>/gold.parquet
```

`validate_job.py` rejoue le thème avec DuckDB sur les mêmes fichiers (gardés dans
`.cache/pipeline/`) et affiche les lignes présentes d'un seul côté. Runs du
2 décembre 2026, zéro écart :

| Thème                | Lignes silver | Lignes gold |
| -------------------- | ------------- | ----------- |
| `sales`              | 7 302 732     | 225 269     |
| `income`             | 942 948       | 34 924      |
| `population`         | 3 467 079     | 105 063     |
| `employment`         | 14 988 988    | 105 063     |
| `housing`            | 9 980 985     | 105 063     |
| `facilities`         | 1 349 260     | 35 040      |
| `rents`              | 139 600       | 139 600     |
| `risks`              | 474 954       | 34 875      |
| `energy`             | 16 091 381    | 60 895      |
| `businesses`         | 7 708 800     | 175 200     |
| `business_creations` | 4 905 600     | 175 200     |
| `vacancy`            | 244 384       | 174 570     |
| `consumption`        | 3 787 334     | 174 262     |
| `crime`              | 5 238 000     | 174 600     |
| `primary_schools`    | 97 080        | 53 722      |
| `middle_schools`     | 21 061        | 11 476      |
| `medical_access`     | 104 808       | 105 027     |
| `fibre`              | 34 919        | 35 040      |
| `radon`              | 36 093        | 34 912      |
| `condominiums`       | 658 085       | 35 040      |
| `construction`       | 1 950 492     | 174 975     |
| `social_housing`     | 5 416 826     | 35 040      |
| `high_schools`       | 32 485        | 5 663       |
| `water`              | 1 628 018     | 34 810      |
| `coastline`          | 371           | 34 875      |
| `land_cover`         | 286 788       | 34 992      |
| `addresses`          | 2 201 926     | 35 006      |
