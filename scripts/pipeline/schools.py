"""LEM-18: schools per commune (Education nationale): the social position index
(IPS) of primary and middle schools, and the results of general and
technological high schools.

Run by `job.py` on Databricks (`run.py primary_schools`, `middle_schools`,
`high_schools`).
Each file is one row per school and school year, with the IPS of its pupils:
the higher, the more favoured their families. The two files share their
column names, hence their queries.
- silver: one row per school and year, its commune resolved in the COG;
- gold: per commune or arrondissement and year, the schools and their IPS.

A school of a former commune is counted in the commune that now holds it, a
school of an arrondissement also in its commune. The mean is over schools,
not pupils: the files do not give the number of pupils. No level above the
commune is computed. The self-checks are in `tests/test_services.py` and
`tests/test_supply_environment.py` (high schools).
"""

# `year` is the year the school year starts. `NS` (not significant) is no IPS.
SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  cast(substr(r.rentree_scolaire, 1, 4) as int) as year,
  r.uai,
  r.secteur = 'public' as public,
  try_cast(r.ips as decimal(5, 1)) as ips,
  c.commune_code,
  r.code_insee_de_la_commune as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.code_insee_de_la_commune
"""

# The mean divides an exact sum: an average of floating-point numbers would not
# round alike in the two engines.
GOLD_SQL = """
with placed as (
  select level, code, year, public, ips from silver where exclusion is null
  union all
  select 'commune', commune_code, year, public, ips
  from silver where exclusion is null and level = 'arrondissement'
)
select level, code, year,
  cast(count(*) as int) as schools,
  cast(count(case when public then 1 end) as int) as public_schools,
  cast(count(ips) as int) as schools_with_ips,
  cast(sum(ips) as double) / nullif(count(ips), 0) as mean_ips,
  min(ips) as lowest_ips,
  max(ips) as highest_ips
from placed
group by level, code, year
"""

# One row per high school and exam session. The value added is the pass rate
# minus the rate expected from the pupils the school takes in: 0 is as expected.
# It is written `-5.0`, which Spark does not read as an integer.
HIGH_SCHOOLS_SILVER = """
select
  c.territory_level as level,
  c.territory_code as code,
  cast(r.annee as int) as year,
  r.uai,
  r.secteur = 'public' as public,
  try_cast(r.presents_total as int) as candidates,
  try_cast(r.taux_reu_total as decimal(5, 1)) as pass_rate,
  cast(try_cast(r.va_reu_total as decimal(5, 1)) as int) as value_added,
  c.commune_code,
  r.code_commune as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.code_commune
"""

# Rates of several schools are weighted by their candidates, from exact sums.
# The last five sessions are published, the silver keeps them all.
HIGH_SCHOOLS_GOLD = """
with placed as (
  select level, code, year, public, candidates, pass_rate, value_added
  from silver where exclusion is null
  union all
  select 'commune', commune_code, year, public, candidates, pass_rate, value_added
  from silver where exclusion is null and level = 'arrondissement'
)
select level, code, year,
  cast(count(*) as int) as schools,
  cast(count(case when public then 1 end) as int) as public_schools,
  cast(sum(candidates) as int) as candidates,
  cast(sum(pass_rate * candidates) as double)
    / nullif(sum(case when pass_rate is not null then candidates end), 0) as pass_rate,
  cast(sum(value_added * candidates) as double)
    / nullif(sum(case when value_added is not null then candidates end), 0) as value_added
from placed
where year >= 2021
group by level, code, year
"""


def ips(source: str, filename: str) -> dict:
    return {
        "source": source,
        "inputs": {"rows": {"file": filename, "sep": ";"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }


THEMES = {
    "primary_schools": ips("ips-ecoles", "fr-en-ips-ecoles-ap2022.csv"),
    "middle_schools": ips("ips-colleges", "fr-en-ips-colleges-ap2023.csv"),
    "high_schools": {
        "source": "lycees-gt-va",
        "inputs": {"rows": {"sep": ";"}},
        "silver": HIGH_SCHOOLS_SILVER,
        "gold": HIGH_SCHOOLS_GOLD,
    },
}
