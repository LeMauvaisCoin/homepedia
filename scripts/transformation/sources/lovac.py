"""LEM-18: vacant private dwellings per commune, from LOVAC (Cerema, DGALN).

Run by `spark_job.py` on Databricks (`submit_job.py vacancy`). The file is one row per
commune or municipal arrondissement and three columns per vintage: private
dwellings, vacant ones, and those vacant for more than two years. Vintage N
describes 1 January N-1. A count under statistical secrecy is `s`.
- silver: one row per territory and vintage, `s` read as null, and so are the
  zeros the file writes for a commune restored after the vintage;
- gold: the rows kept, and Paris, Lyon and Marseille as the sum of their
  arrondissements, which the file gives instead of the commune.

Secrecy hides small counts, so a sum over communes would be too low: no level
above the commune is computed. The self-check is in `tests/test_lovac.py`.
"""

# One row per vintage out of the three columns of each; the 2026 vintage has
# no dwelling stock yet. A commune restored since was part of another on the
# day a vintage describes: the file gives it three zeros, which are no count.
SILVER_SQL = """
with vintages as (
  select 2020 as year union all select 2021 union all select 2022 union all select 2023
  union all select 2024 union all select 2025 union all select 2026
),
lines as (
  select r.CODGEO_26 as source_code, v.year,
    case v.year
      when 2020 then r.ff_pp_total_20 when 2021 then r.ff_pp_total_21
      when 2022 then r.ff_pp_total_22 when 2023 then r.ff_pp_total_23
      when 2024 then r.ff_pp_total_24 when 2025 then r.ff_pp_total_25
    end as total,
    case v.year
      when 2020 then r.pp_vacant_20 when 2021 then r.pp_vacant_21
      when 2022 then r.pp_vacant_22 when 2023 then r.pp_vacant_23
      when 2024 then r.pp_vacant_24 when 2025 then r.pp_vacant_25
      else r.pp_vacant_26
    end as vacant,
    case v.year
      when 2020 then r.pp_vacant_plus_2ans_20 when 2021 then r.pp_vacant_plus_2ans_21
      when 2022 then r.pp_vacant_plus_2ans_22 when 2023 then r.pp_vacant_plus_2ans_23
      when 2024 then r.pp_vacant_plus_2ans_24 when 2025 then r.pp_vacant_plus_2ans_25
      else r.pp_vacant_plus_2ans_26
    end as long_vacant
  from rows r
  cross join vintages v
),
placed as (
  select l.*, c.territory_level, c.territory_code, c.commune_code, c.source_code as known,
    coalesce(
      make_date(l.year - 1, 1, 1) < cast(c.restored_on as date)
      and try_cast(l.total as int) = 0 and try_cast(l.vacant as int) = 0
      and try_cast(l.long_vacant as int) = 0,
      false
    ) as not_yet_restored
  from lines l
  left join codes c on c.source_code = l.source_code
)
select
  territory_level as level,
  territory_code as code,
  year,
  case when not not_yet_restored then try_cast(total as int) end as private_dwellings,
  case when not not_yet_restored then try_cast(vacant as int) end as vacant_dwellings,
  case when not not_yet_restored then try_cast(long_vacant as int) end as long_vacant_dwellings,
  commune_code,
  source_code,
  case when known is null then 'out_of_cog' end as exclusion
from placed
"""

# A sum is published only when none of its parts is secret. The last five
# vintages are published, the silver keeps them all.
GOLD_SQL = """
with parts as (
  select level, code, year, private_dwellings, vacant_dwellings, long_vacant_dwellings
  from silver where exclusion is null
  union all
  select 'commune', commune_code, year, private_dwellings, vacant_dwellings,
    long_vacant_dwellings
  from silver where exclusion is null and level = 'arrondissement'
)
select level, code, year,
  cast(case when count(*) = count(private_dwellings) then sum(private_dwellings) end as int)
    as private_dwellings,
  cast(case when count(*) = count(vacant_dwellings) then sum(vacant_dwellings) end as int)
    as vacant_dwellings,
  cast(case when count(*) = count(long_vacant_dwellings) then sum(long_vacant_dwellings) end
    as int) as long_vacant_dwellings
from parts
where year >= 2022
group by level, code, year
"""

THEMES = {
    "vacancy": {
        "source": "lovac",
        "inputs": {
            "rows": {"file": "lovac-opendata-communes26.csv", "sep": ";", "encoding": "cp1252"}
        },
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
