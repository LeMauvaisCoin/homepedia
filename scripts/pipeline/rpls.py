"""LEM-18: social housing per territory, from the RPLS register (SDES).

Run by `job.py` on Databricks (`run.py social_housing`). The file is one row
per dwelling of a social landlord on 1 January 2025.
- silver: one row per dwelling, its commune resolved in the COG;
- gold: dwellings at every level, counted from the dwellings.

The register is exhaustive: a commune of the COG without a row has no social
dwelling, a true zero. The self-check is in `tests/test_supply_environment.py`.
"""

# `kind` is I (house), C (flat) or E (student housing).
SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  2025 as year,
  r.TYPECONST_CODE as kind,
  try_cast(r.CONSTRUCT as int) as built,
  r.QPV_CODE = '1' as priority_district,
  r.DPEENERGIE as energy_label,
  c.commune_code, c.departement_code, c.region_code,
  r.DEPCOM as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.DEPCOM
"""

# A dwelling of an arrondissement also counts in its commune. The energy
# label is missing for part of the stock: its count goes with the labels.
GOLD_SQL = """
with kept as (
  select level, code, commune_code, departement_code, region_code,
    case when kind = 'I' then 1 else 0 end as house,
    case when priority_district then 1 else 0 end as priority,
    case when built >= 2015 then 1 else 0 end as recent,
    case when energy_label is not null then 1 else 0 end as labelled,
    case when energy_label in ('E', 'F', 'G') then 1 else 0 end as low_label
  from silver where exclusion is null
),
placed as (
  select level, code, house, priority, recent, labelled, low_label from kept
  union all
  select 'commune', commune_code, house, priority, recent, labelled, low_label
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, house, priority, recent, labelled, low_label from kept
  union all
  select 'region', region_code, house, priority, recent, labelled, low_label from kept
  union all
  select 'national', 'FR', house, priority, recent, labelled, low_label from kept
),
territories as (
  select distinct territory_level as level, territory_code as code from codes
  where source_code = territory_code
  union
  select distinct level, code from placed
)
select t.level, t.code, 2025 as year,
  cast(count(p.code) as int) as social_dwellings,
  cast(coalesce(sum(p.house), 0) as int) as houses,
  cast(coalesce(sum(p.priority), 0) as int) as in_priority_districts,
  cast(coalesce(sum(p.recent), 0) as int) as built_since_2015,
  cast(coalesce(sum(p.labelled), 0) as int) as with_energy_label,
  cast(coalesce(sum(p.low_label), 0) as int) as energy_label_e_f_g
from territories t
left join placed p on p.level = t.level and p.code = t.code
group by t.level, t.code
"""

THEMES = {
    "social_housing": {
        "source": "rpls",
        "inputs": {"rows": {"sep": ";"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
