# Pipeline : du bronze à la base

Le pipeline transforme le bronze de R2 ([bronze.md](bronze.md)) en silver
(données nettoyées) puis en gold (indicateurs), et publie le gold dans
PostgreSQL. Les traitements lourds tournent en Jobs Databricks
([ADR-0004](architecture/0004-traitements-en-jobs-databricks.md)) ; le
modèle d'arrivée est décrit dans
[ADR-0005](architecture/0005-modele-geographique-millesime.md).

## Chaîne

```
R2 raw/  ──geography.py──▶  R2 silver/cog/2025/codes.parquet ──┐
   │                        └─▶ territories, territory_code_aliases
   │                                                           ▼
   └──────── run.py <thème> (Job Databricks job.py) ───────────┤
                 ├─▶ R2 silver/<source>/<version>/silver.parquet
                 ├─▶ R2 gold/<thème>/<run>/gold.parquet
                 └─▶ MongoDB rejects (effectifs exclus par motif)
                                    │
                      publish.py <thème> <clé gold>
                                    ▼
                 publications, datasets, <thème>_indicators
```

| Script                          | Où il tourne | Rôle                                                                                                       |
| ------------------------------- | ------------ | ---------------------------------------------------------------------------------------------------------- |
| `scripts/pipeline/geography.py` | Poste local  | Codes de commune acceptés (courants, arrondissements, anciens) vers R2 ; territoires et alias vers la base |
| `scripts/pipeline/job.py`       | Databricks   | Le Job de tous les thèmes : lit le bronze, exécute les requêtes du thème, écrit silver et gold             |
| `scripts/pipeline/themes.py`    | —            | Liste des thèmes ; leurs requêtes sont dans `sales.py`, `insee.py`, `rents.py`, `risks.py` et `energy.py`  |
| `scripts/pipeline/run.py`       | Poste local  | Dépose le Job et son plan, le soumet, copie les effectifs exclus dans MongoDB                              |
| `scripts/pipeline/publish.py`   | Poste local  | Charge le gold dans la table du thème et bascule la publication                                            |
| `scripts/pipeline/compare.py`   | Poste local  | Rejoue le Job avec DuckDB et compare son gold à celui de Databricks                                        |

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

Ajouter un thème : ses requêtes et son entrée dans `THEMES`, une migration
pour sa table et ses lignes de `sources` et `indicators`, un test dans
`scripts/pipeline/tests/`.

## Lancer

Variables : celles du bronze (`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
`MONGODB_URI`), un profil Databricks `homepedia` dans `~/.databrickscfg`, et
`DATABASE_URL` pour les deux scripts qui écrivent en base. Le Job lit R2 avec
les secrets du scope Databricks `homepedia`.

```sh
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55322/postgres   # base locale
uv run --env-file .env scripts/pipeline/geography.py
uv run --env-file .env scripts/pipeline/run.py sales          # affiche la clé gold
uv run --env-file .env scripts/pipeline/publish.py sales gold/sales/<run>/gold.parquet
```

`DATABASE_URL` désigne la base à remplir : la base locale par défaut. Publier
dans la base hébergée est une décision humaine, comme
`bun run supabase:deploy` ([supabase.md](supabase.md)).

Chaque étape se relance sans effet de bord : `geography.py` met à jour les
territoires en place, le Job réécrit ses fichiers, `publish.py` crée une
nouvelle publication. Lancer les Jobs l'un après l'autre : deux `run.py`
simultanés se disputent le dépôt de `job.py`.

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

Sources : cinq fichiers Melodi. Une ligne est une observation : un
territoire, une année, quelques dimensions et une valeur. L'INSEE publie
lui-même chaque niveau, donc rien n'est agrégé ici.

### Silver

La même requête pour les cinq fichiers : elle garde les lignes de nos cinq
niveaux (`COM`, `ARM`, `DEP`, `REG` et `FRANCE` pour la France entière `F`),
écarte les autres zonages (EPCI, bassins de vie, unités urbaines) et type la
valeur. Les fichiers sont déjà en géographie 2025 : aucun code de commune
n'est hors COG ni converti (mesuré le 2 décembre 2026). Un code inconnu
serait exclu avec le motif `out_of_cog`.

### Gold

Une ligne par territoire et par année, une colonne par indicateur. Chaque
colonne est la valeur d'une case du fichier, lue telle quelle :

| Thème        | Indicateurs                                                                                         | Case lue                                                  |
| ------------ | --------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| `income`     | Niveau de vie médian (€/an), taux de pauvreté (%)                                                   | Mesures `MED_SL` et `PR_MD60`                             |
| `population` | Population, et sept tranches d'âge                                                                  | Les deux sexes, tranches sans recouvrement                |
| `employment` | 15-64 ans : population, actifs, actifs occupés, chômeurs                                            | Les deux sexes, tous diplômes                             |
| `housing`    | Logements, résidences principales, secondaires, vacants, maisons, appartements, statut d'occupation | Mesure `DWELLINGS`, toutes les autres dimensions au total |
| `facilities` | Équipements, et les sept domaines de la BPE                                                         | Totaux de domaine, jamais la somme des types              |

Les définitions et unités sont dans la table `indicators`.

Trois états à ne pas confondre :

- **valeur vide** : secret statistique. Filosofi publie le niveau de vie
  médian de 30 794 communes sur 34 768, et le taux de pauvreté de 5 242 ;
- **pas de ligne** : territoire non couvert. Filosofi n'a pas les départements `971`,
  `972`, `973` et `976` (Guadeloupe, Martinique, Guyane, Mayotte) ni de
  niveau national (son total `FM` est la France métropolitaine) ; ces
  fichiers du recensement n'ont pas Mayotte ;
- **zéro** : vrai zéro. La BPE ne liste que ce qui existe, donc chaque
  territoire du COG reçoit sa ligne et un équipement absent vaut `0`.

Les effectifs du recensement sont des estimations pondérées, donc non
entières : les arrondir à l'affichage. Les taux (chômage, vacance, part de
propriétaires) se calculent à la lecture depuis les effectifs.

### Publication

`publish.py` charge les indicateurs d'un thème sous une nouvelle publication, retire la
précédente et publie la nouvelle dans une seule transaction. La publication
retirée est gardée jusqu'à la suivante, pour revenir en arrière en rebasculant
les statuts.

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
d'inondation (TRI) et le retrait-gonflement des argiles viennent de l'API
Géorisques, pas encore collectée ([bronze.md](bronze.md)).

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
| `out_of_cog`      | Code de commune absent du COG 2025 et de ses alias              | 64         |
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
uv run scripts/pipeline/tests/test_geography.py   # résolution des anciens codes
uv run scripts/pipeline/tests/test_sales.py       # un cas par règle, résultats connus
uv run scripts/pipeline/tests/test_insee.py       # chaque thème INSEE, cases à ne pas compter
uv run scripts/pipeline/tests/test_rents_risks.py # loyers et risques, codes anciens et hors COG
uv run scripts/pipeline/tests/test_energy.py      # DPE, un cas par règle
```

Les requêtes du Job sont du SQL que Spark et DuckDB exécutent tous les deux :
les tests les rejouent sur de petits exemples sans cluster. `bun run check`
les lance.

Ces tests ne remplacent pas la comparaison avec Databricks : les deux moteurs
diffèrent sur des détails (une apostrophe doublée dans un littéral n'est pas
lue de la même façon). Après un changement de requête, relancer le Job puis :

```sh
uv run --env-file .env scripts/pipeline/compare.py sales gold/sales/<run>/gold.parquet
```

`compare.py` rejoue le thème avec DuckDB sur les mêmes fichiers (gardés dans
`.cache/pipeline/`) et affiche les lignes présentes d'un seul côté. Runs du
2 décembre 2026, zéro écart :

| Thème        | Lignes silver | Lignes gold |
| ------------ | ------------- | ----------- |
| `sales`      | 7 302 732     | 225 269     |
| `income`     | 942 948       | 34 924      |
| `population` | 3 467 079     | 105 063     |
| `employment` | 14 988 988    | 105 063     |
| `housing`    | 9 980 985     | 105 063     |
| `facilities` | 1 349 260     | 35 040      |
| `rents`      | 139 600       | 139 600     |
| `risks`      | 474 954       | 34 875      |
| `energy`     | 16 091 381    | 60 895      |
