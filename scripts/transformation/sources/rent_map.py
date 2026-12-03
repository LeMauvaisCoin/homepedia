"""LEM-18: rents of the 2025 rent map (ANIL, ministry in charge of housing).

Run by `spark_job.py` on Databricks (`submit_job.py rents`). The map is four files, one per
segment (all flats, flats of 1-2 rooms, flats of 3 rooms and more, houses),
one row per commune or municipal arrondissement: a rent per m² charges
included, predicted from listings.
- silver: the four files stacked, numbers typed (decimal comma);
- gold: the rows kept, one per territory and segment.

A rent cannot be summed or averaged: a former commune code is excluded
(`former_code`) rather than merged into its commune, and no other level is
computed. The self-check is in `tests/test_rent_map.py`.
"""

SILVER_SQL = """
with lines as (
  select 'flat' as segment, INSEE_C, loypredm2, lwr_IPm2, upr_IPm2, TYPPRED, nbobs_com
  from flats
  union all
  select 'flat_1_2_rooms', INSEE_C, loypredm2, lwr_IPm2, upr_IPm2, TYPPRED, nbobs_com
  from small_flats
  union all
  select 'flat_3_rooms_plus', INSEE_C, loypredm2, lwr_IPm2, upr_IPm2, TYPPRED, nbobs_com
  from large_flats
  union all
  select 'house', INSEE_C, loypredm2, lwr_IPm2, upr_IPm2, TYPPRED, nbobs_com
  from houses
)
select
  c.territory_level as level,
  c.territory_code as code,
  2025 as year,
  l.segment,
  try_cast(replace(l.loypredm2, ',', '.') as double) as rent_m2,
  try_cast(replace(l.lwr_IPm2, ',', '.') as double) as rent_m2_low,
  try_cast(replace(l.upr_IPm2, ',', '.') as double) as rent_m2_high,
  l.TYPPRED as estimated_on,
  try_cast(l.nbobs_com as int) as observations,
  l.INSEE_C as source_code,
  case
    when c.source_code is null then 'out_of_cog'
    when c.territory_code <> l.INSEE_C then 'former_code'
  end as exclusion
from lines l
left join codes c on c.source_code = l.INSEE_C
"""

GOLD_SQL = """
select level, code, year, segment, rent_m2, rent_m2_low, rent_m2_high, estimated_on, observations
from silver
where exclusion is null
"""


def segment(filename: str) -> dict:
    return {"file": filename, "sep": ";", "encoding": "cp1252"}


THEMES = {
    "rents": {
        "source": "loyers",
        "inputs": {
            "flats": segment("pred-app-mef-dhup.csv"),
            "small_flats": segment("pred-app12-mef-dhup.csv"),
            "large_flats": segment("pred-app3-mef-dhup.csv"),
            "houses": segment("pred-mai-mef-dhup.csv"),
        },
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
