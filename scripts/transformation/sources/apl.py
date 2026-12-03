"""LEM-18: access to general practitioners per commune (APL, DREES).

Run by `spark_job.py` on Databricks (`submit_job.py medical_access`). The workbook has one
sheet per year (2022 to 2024), one row per commune or municipal
arrondissement: the APL, the number of consultations within reach per
inhabitant and per year, given the age of the population and the supply and
demand of the neighbouring communes.
- silver: the three sheets stacked, typed, the commune resolved in the COG;
- gold: the communes, and every level above as the mean DREES prescribes,
  weighted by the standardised population.

A former commune code is merged into the commune that now holds it by the
same weighted mean. The file leaves Mayotte out: no national row, which
would not be France. A row without inhabitants is a commune restored after
the year of the sheet: its APL describes nobody, so it is excluded
(`no_population`). The self-check is in `tests/test_apl.py`.
"""

SILVER_SQL = """
with lines as (
  select 2022 as year, code, apl, apl_under_65, standardized_population, population from apl_2022
  union all
  select 2023, code, apl, apl_under_65, standardized_population, population from apl_2023
  union all
  select 2024, code, apl, apl_under_65, standardized_population, population from apl_2024
)
select
  c.territory_level as level,
  c.territory_code as code,
  l.year,
  try_cast(l.apl as double) as apl,
  try_cast(l.apl_under_65 as double) as apl_under_65,
  try_cast(l.standardized_population as double) as standardized_population,
  try_cast(l.population as double) as population,
  c.commune_code, c.departement_code, c.region_code,
  l.code as source_code,
  case
    when c.source_code is null then 'out_of_cog'
    when try_cast(l.population as double) = 0 then 'no_population'
  end as exclusion
from lines l
left join codes c on c.source_code = l.code
where l.code is not null
"""

# A territory made of one row keeps its value as published. Paris, Lyon and
# Marseille are given by arrondissement: a row at commune level for one of
# them would be counted twice, so it is left out of the levels above.
GOLD_SQL = """
with kept as (
  select * from silver where exclusion is null
),
base as (
  select * from kept
  where level = 'arrondissement' or code not in (
    select commune_code from kept where level = 'arrondissement'
  )
),
placed as (
  select level, code, year, apl, apl_under_65, standardized_population, population from kept
  union all
  select 'commune', commune_code, year, apl, apl_under_65, standardized_population, population
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, year, apl, apl_under_65, standardized_population,
    population
  from base
  union all
  select 'region', region_code, year, apl, apl_under_65, standardized_population, population
  from base
)
select level, code, year,
  case when count(*) = 1 then max(apl)
    else sum(apl * standardized_population) / nullif(sum(standardized_population), 0)
  end as apl,
  case when count(*) = 1 then max(apl_under_65)
    else sum(apl_under_65 * standardized_population) / nullif(sum(standardized_population), 0)
  end as apl_under_65,
  cast(round(sum(population)) as int) as population
from placed
group by level, code, year
"""


def sheet(year: int) -> dict:
    # Ten title rows, then: code, name, the APL for four age limits of the
    # practitioners, the standardised population and the population.
    return {
        "sheet": f"APL {year}",
        "skip": 10,
        "columns": [
            *("code", "name", "apl", "apl_under_65", "apl_under_62", "apl_under_60"),
            *("standardized_population", "population"),
        ],
    }


THEMES = {
    "medical_access": {
        "source": "apl-medecins",
        "inputs": {f"apl_{year}": sheet(year) for year in (2022, 2023, 2024)},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
