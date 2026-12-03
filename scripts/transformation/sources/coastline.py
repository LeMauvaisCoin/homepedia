"""LEM-18: communes exposed to the retreat of the coastline (decree 2026-95).

Run by `spark_job.py` on Databricks (`submit_job.py coastline`).

The communes listed by the decree must adapt their planning to the retreat of
the coastline. One row per listed commune.
- silver: the list, the commune resolved in the COG;
- gold: every commune of the COG, listed or not.

The self-check is in `tests/test_coastline.py`.
"""

# The history is a list of decrees, oldest first: `2023_698` is a decree of 2023.
COASTLINE_SILVER = """
select
  c.territory_level as level,
  c.territory_code as code,
  2026 as year,
  r.is_currently_active = 'True' as listed,
  try_cast(regexp_extract(r.trait_de_cote_historique, '([0-9]{4})_', 1) as int) as listed_since,
  r.code_commune as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.code_commune
"""

COASTLINE_GOLD = """
with communes as (
  select distinct territory_code as code from codes
  where source_code = territory_code and territory_level = 'commune'
),
listed as (
  select code, min(listed_since) as listed_since
  from silver where exclusion is null and listed
  group by code
)
select 'commune' as level, t.code, 2026 as year,
  l.code is not null as erosion_listed,
  l.listed_since
from communes t
left join listed l on l.code = t.code
"""

THEMES = {
    "coastline": {
        "source": "trait-de-cote",
        "inputs": {"rows": {}},
        "silver": COASTLINE_SILVER,
        "gold": COASTLINE_GOLD,
    },
}
