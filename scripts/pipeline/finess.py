"""LEM-18: health and care establishments per territory (FINESS, May 2026).

Run by `job.py` on Databricks (`run.py health_facilities`). The source has no
header and two record types; the job keeps the `structureet` records, one per
open establishment.
- silver: one row per establishment, its category and its commune resolved
  in the COG;
- gold: establishments and five families of them, at every level.

FINESS writes a commune as a département and three digits, and an overseas
département as `9A` to `9F`: `9A` and `101` is the commune `97101`.

The self-check is in `tests/test_remaining.py`.
"""

COLUMNS = [
    "nofinesset",
    "nofinessej",
    "rs",
    "rslongue",
    "complrs",
    "compldistrib",
    "numvoie",
    "typvoie",
    "voie",
    "compvoie",
    "lieuditbp",
    "commune",
    "departement",
    "libdepartement",
    "ligneacheminement",
    "telephone",
    "telecopie",
    "categetab",
    "libcategetab",
    "categagretab",
]

SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  2026 as year,
  r.nofinesset as establishment,
  r.categetab as category,
  r.categagretab as category_group,
  c.commune_code, c.departement_code, c.region_code,
  r.source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from (
  select *,
    case
      when departement in ('9A', '9B', '9C', '9D', '9E', '9F') then concat('97', commune)
      when departement = '9J' then concat('98', commune)
      else concat(departement, commune)
    end as source_code
  from rows
) r
left join codes c on c.source_code = r.source_code
"""

# Paris, Lyon and Marseille are given by arrondissement: a row at commune
# level for one of them would be counted twice in the levels above.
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
  select level, code, category, category_group from kept
  union all
  select 'commune', commune_code, category, category_group
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, category, category_group from base
  union all
  select 'region', region_code, category, category_group from base
  union all
  select 'national', 'FR', category, category_group from base
)
select level, code, 2026 as year,
  cast(count(*) as int) as establishments,
  cast(count(case when category_group in ('1101', '1102', '1106') then 1 end) as int)
    as hospitals,
  cast(count(case when category = '620' then 1 end) as int) as pharmacies,
  cast(count(case when category_group = '3101' then 1 end) as int) as laboratories,
  cast(count(case when category_group in ('2201', '2206') then 1 end) as int)
    as health_centres,
  cast(count(case when category_group = '4401' then 1 end) as int) as elderly_homes
from placed
group by level, code
"""

THEMES = {
    "health_facilities": {
        "source": "finess",
        "inputs": {"rows": {"records": "structureet", "columns": COLUMNS}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
