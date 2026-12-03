"""LEM-18: recorded crime per commune (ministry of the Interior, SSMSI).

Run by `spark_job.py` on Databricks (`submit_job.py crime`). The file is one row per
commune or municipal arrondissement, year (2016 to 2025) and indicator: what
police and gendarmerie recorded, counted where the offence took place. A
count too small to be published is `ndiff`, without a value.
- silver: every row, typed, its commune resolved in the COG;
- gold: one row per territory and year, one column per indicator.

Unpublished counts would be missing from a sum, so no level above the commune
is computed. The self-check is in `tests/test_crime.py`.
"""

SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  cast(r.annee as int) as year,
  r.indicateur as indicator,
  r.unite_de_compte as unit,
  try_cast(r.nombre as int) as recorded,
  r.est_diffuse = 'diff' as published,
  try_cast(r.insee_pop as int) as population,
  try_cast(r.insee_log as int) as dwellings,
  r.CODGEO_2026 as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.CODGEO_2026
"""

# An unpublished count stays null. `_` stands for an accent or an apostrophe,
# which the two engines do not read alike in a literal. The last five years
# are published, the silver keeps them all.
GOLD_SQL = """
with counted as (
  select level, code, year, indicator,
    case when count(*) = count(recorded) then sum(recorded) end as recorded,
    sum(population) as population,
    sum(dwellings) as dwellings
  from silver
  where exclusion is null and year >= 2021
  group by level, code, year, indicator
)
select level, code, year,
  cast(max(population) as int) as population,
  cast(max(dwellings) as int) as dwellings,
  cast(max(case when indicator = 'Violences physiques intrafamiliales' then recorded end) as int)
    as domestic_violence,
  cast(max(case when indicator = 'Violences physiques hors cadre familial' then recorded end)
    as int) as other_violence,
  cast(max(case when indicator = 'Violences sexuelles' then recorded end) as int)
    as sexual_violence,
  cast(max(case when indicator = 'Vols avec armes' then recorded end) as int) as armed_robberies,
  cast(max(case when indicator = 'Vols violents sans arme' then recorded end) as int)
    as violent_thefts,
  cast(max(case when indicator = 'Vols sans violence contre des personnes' then recorded end)
    as int) as thefts,
  cast(max(case when indicator = 'Cambriolages de logement' then recorded end) as int)
    as burglaries,
  cast(max(case when indicator like 'Vols de v_hicule' then recorded end) as int)
    as vehicle_thefts,
  cast(max(case when indicator like 'Vols dans les v_hicules' then recorded end) as int)
    as thefts_from_vehicles,
  cast(max(case when indicator like 'Vols d_accessoires%' then recorded end) as int)
    as vehicle_accessory_thefts,
  cast(max(case when indicator like 'Destructions%' then recorded end) as int) as vandalism,
  cast(max(case when indicator like 'Escroqueries%' then recorded end) as int) as fraud,
  cast(max(case when indicator like 'Trafic de stup_fiants' then recorded end) as int)
    as drug_trafficking,
  cast(max(case when indicator like 'Usage de stup_fiants' then recorded end) as int)
    as drug_use,
  cast(max(case when indicator like 'Usage de stup_fiants (AFD)' then recorded end) as int)
    as drug_use_fines
from counted
group by level, code, year
"""

THEMES = {
    "crime": {
        "source": "delinquance",
        "inputs": {
            "rows": {
                "file": "donnee-data.gouv-2025-geographie2026-produit-le2026-06-25.csv.gz",
                "sep": ";",
            }
        },
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
