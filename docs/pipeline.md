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
   └──────── run.py sales (Job Databricks sales_job.py) ───────┤
                 ├─▶ R2 silver/dvf/<version>/silver.parquet
                 ├─▶ R2 gold/sales/<run>/gold.parquet
                 └─▶ MongoDB rejects (effectifs exclus par motif)
                                    │
                         publish.py <clé gold>
                                    ▼
                 publications, datasets, sales_indicators
```

| Script                          | Où il tourne | Rôle                                                                                                       |
| ------------------------------- | ------------ | ---------------------------------------------------------------------------------------------------------- |
| `scripts/pipeline/geography.py` | Poste local  | Codes de commune acceptés (courants, arrondissements, anciens) vers R2 ; territoires et alias vers la base |
| `scripts/pipeline/sales_job.py` | Databricks   | DVF : silver par mutation, gold par territoire                                                             |
| `scripts/pipeline/run.py`       | Poste local  | Dépose et soumet le Job, copie les effectifs exclus dans MongoDB                                           |
| `scripts/pipeline/publish.py`   | Poste local  | Charge le gold dans la base et bascule la publication                                                      |

## Lancer

Variables : celles du bronze (`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
`MONGODB_URI`), un profil Databricks `homepedia` dans `~/.databrickscfg`, et
`DATABASE_URL` pour les deux scripts qui écrivent en base. Le Job lit R2 avec
les secrets du scope Databricks `homepedia`.

```sh
export DATABASE_URL=postgresql://postgres:postgres@127.0.0.1:55322/postgres   # base locale
uv run --env-file .env scripts/pipeline/geography.py
uv run --env-file .env scripts/pipeline/run.py sales          # affiche la clé gold
uv run --env-file .env scripts/pipeline/publish.py gold/sales/<run>/gold.parquet
```

`DATABASE_URL` désigne la base à remplir : la base locale par défaut. Publier
dans la base hébergée est une décision humaine, comme
`bun run supabase:deploy` ([supabase.md](supabase.md)).

Chaque étape se relance sans effet de bord : `geography.py` met à jour les
territoires en place, le Job réécrit ses fichiers, `publish.py` crée une
nouvelle publication.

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

### Publication

`publish.py` charge les indicateurs sous une nouvelle publication, retire la
précédente et publie la nouvelle dans une seule transaction. La publication
retirée est gardée jusqu'à la suivante, pour revenir en arrière en rebasculant
les statuts.

## Vérifier

```sh
uv run scripts/pipeline/tests/test_geography.py   # résolution des anciens codes
uv run scripts/pipeline/tests/test_sales.py       # un cas par règle, résultats connus
```

Les deux requêtes du Job sont du SQL que Spark et DuckDB exécutent tous les
deux : `test_sales.py` les rejoue sur un petit exemple sans cluster.
`bun run check` lance ces deux tests.

Ce test ne remplace pas la comparaison avec Databricks : les deux moteurs
diffèrent sur des détails (une apostrophe doublée dans un littéral n'est pas
lue de la même façon). Après un changement de requête, comparer le silver et
le gold du Job avec ceux que DuckDB produit sur le même fichier. Le run du
1er décembre 2026 donne zéro écart sur 7 302 732 mutations et 225 269 lignes
d'indicateurs.
