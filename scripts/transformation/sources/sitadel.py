"""LEM-18: dwellings authorised by building permits, from Sitadel (SDES).

Run by `spark_job.py` on Databricks (`submit_job.py construction`). The file is one row
per planning permission that creates dwellings, since 2013, with its state:
2 authorised, 4 cancelled, 5 started, 6 completed.
- silver: one row per permission, its commune resolved in the COG, each
  exclusion with its reason;
- gold: permissions and dwellings per territory and year of authorisation,
  every level counted from the permissions.

A permission is not a dwelling built: starts and completions are declared by
the holder, late or never. The self-check is in `tests/test_sitadel.py`.
"""

SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  cast(substr(r.DATE_REELLE_AUTORISATION, 1, 4) as int) as year,
  r.TYPE_DAU as permit_type,
  r.NUM_DAU as permit,
  try_cast(r.ETAT_DAU as int) as state,
  try_cast(r.NB_LGT_TOT_CREES as int) as dwellings,
  try_cast(r.NB_LGT_IND_CREES as int) as houses,
  try_cast(r.NB_LGT_COL_CREES as int) as flats,
  c.departement_code, c.region_code,
  r.COMM as source_code,
  case
    when c.source_code is null then 'out_of_cog'
    when r.ETAT_DAU = '4' then 'cancelled'
  end as exclusion
from rows r
left join codes c on c.source_code = r.COMM
"""

# The five full years are published, the silver keeps them all. The file
# lists every permission: a commune without one gets its row, with true zeros.
GOLD_SQL = """
with kept as (
  select * from silver where exclusion is null and year between 2021 and 2025
),
placed as (
  select level, code, year, state, dwellings, houses, flats from kept
  union all
  select 'departement', departement_code, year, state, dwellings, houses, flats from kept
  union all
  select 'region', region_code, year, state, dwellings, houses, flats from kept
  union all
  select 'national', 'FR', year, state, dwellings, houses, flats from kept
),
territories as (
  select distinct territory_level as level, territory_code as code from codes
  where source_code = territory_code and territory_level = 'commune'
  union
  select distinct level, code from placed
)
select t.level, t.code, y.year,
  cast(count(p.code) as int) as permits,
  cast(coalesce(sum(p.dwellings), 0) as int) as dwellings,
  cast(coalesce(sum(p.houses), 0) as int) as houses,
  cast(coalesce(sum(p.flats), 0) as int) as flats,
  cast(coalesce(sum(case when p.state in (5, 6) then p.dwellings end), 0) as int)
    as started_dwellings
from territories t
cross join (select distinct year from kept) y
left join placed p on p.level = t.level and p.code = t.code and p.year = y.year
group by t.level, t.code, y.year
"""

THEMES = {
    "construction": {
        "source": "sitadel",
        "inputs": {"rows": {"sep": ";"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
