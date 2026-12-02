"""LEM-18: INSEE themes read from the Melodi files (Filosofi, census, BPE).

Run by `job.py` on Databricks (`run.py income`, `population`, `employment`,
`housing`, `facilities`). A Melodi file is one observation per row: a
territory (`GEO`, `GEO_OBJECT`), a year, a few dimensions and a value. INSEE
publishes every level itself, so nothing is aggregated here:
- silver: the rows of our five levels, with a typed value, the same query
  for every file;
- gold: one row per territory and year, one column per indicator.

The files of 2025 are already in the COG 2025 geography. A commune code the
COG does not know is still excluded (`out_of_cog`) rather than published.

The self-check in `tests/test_insee.py` runs every query with DuckDB.
"""

# `F` is the whole country. Filosofi only has `FM`, mainland, which is not
# France: it gets no national row.
SILVER_SQL = """
select
  case r.GEO_OBJECT
    when 'COM' then 'commune' when 'ARM' then 'arrondissement'
    when 'DEP' then 'departement' when 'REG' then 'region' else 'national'
  end as level,
  case when r.GEO_OBJECT = 'FRANCE' then 'FR' else r.GEO end as code,
  cast(r.TIME_PERIOD as int) as year,
  try_cast(r.OBS_VALUE as double) as value,
  case when r.GEO_OBJECT in ('COM', 'ARM') and c.source_code is null then 'out_of_cog' end
    as exclusion,
  r.*
from rows r
left join codes c on c.source_code = r.GEO and c.territory_code = r.GEO
where r.GEO_OBJECT in ('COM', 'ARM', 'DEP', 'REG') or (r.GEO_OBJECT = 'FRANCE' and r.GEO = 'F')
"""

# A value under statistical secrecy stays null.
INCOME_GOLD = """
select level, code, year,
  max(case when FILOSOFI_MEASURE = 'MED_SL' then value end) as median_living_standard,
  max(case when FILOSOFI_MEASURE = 'PR_MD60' then value end) as poverty_rate
from silver
where exclusion is null
group by level, code, year
"""

POPULATION_GOLD = """
select level, code, year,
  max(case when AGE = '_T' then value end) as population,
  max(case when AGE = 'Y_LT15' then value end) as population_under_15,
  max(case when AGE = 'Y15T24' then value end) as population_15_24,
  max(case when AGE = 'Y25T39' then value end) as population_25_39,
  max(case when AGE = 'Y40T54' then value end) as population_40_54,
  max(case when AGE = 'Y55T64' then value end) as population_55_64,
  max(case when AGE = 'Y65T79' then value end) as population_65_79,
  max(case when AGE = 'Y_GE80' then value end) as population_80_plus
from silver
where exclusion is null and SEX = '_T'
group by level, code, year
"""

EMPLOYMENT_GOLD = """
select level, code, year,
  max(case when EMPSTA_ENQ = '_T' then value end) as population_15_64,
  max(case when EMPSTA_ENQ = '1T2' then value end) as active_15_64,
  max(case when EMPSTA_ENQ = '1' then value end) as employed_15_64,
  max(case when EMPSTA_ENQ = '2' then value end) as unemployed_15_64
from silver
where exclusion is null and SEX = '_T' and AGE = 'Y15T64' and EDUC = '_T'
group by level, code, year
"""

# `cell` is occupancy|dwelling type|tenure; every other dimension is a total.
HOUSING_GOLD = """
select level, code, year,
  max(case when cell = '_T|_T|_T' then value end) as dwellings,
  max(case when cell = 'DW_MAIN|_T|_T' then value end) as main_residences,
  max(case when cell = 'DW_SEC_DW_OCC|_T|_T' then value end) as secondary_residences,
  max(case when cell = 'DW_VAC|_T|_T' then value end) as vacant_dwellings,
  max(case when cell = '_T|1|_T' then value end) as houses,
  max(case when cell = '_T|2|_T' then value end) as flats,
  max(case when cell = 'DW_MAIN|_T|100' then value end) as owner_occupied,
  max(case when cell = 'DW_MAIN|_T|200' then value end) as rented,
  max(case when cell = 'DW_MAIN|_T|221' then value end) as social_rented
from (select *, concat_ws('|', OCS, TDW, TSH) as cell from silver) cells
where exclusion is null and RP_MEASURE = 'DWELLINGS' and L_STAY = '_T' and CARS = '_T'
  and CARPARK = '_T' and NOR = '_T' and BUILD_END = '_T' and NRG_SRC = '_T'
group by level, code, year
"""

# The BPE has no row for a territory without a facility: every commune of the
# COG gets its row, and a missing count is a true zero.
FACILITIES_GOLD = """
with territories as (
  select distinct territory_level as level, territory_code as code from codes
  where source_code = territory_code
  union
  select distinct level, code from silver where exclusion is null
),
counted as (
  select level, code, FACILITY_DOM as domain, max(value) as facilities from silver
  where exclusion is null and FACILITY_SDOM = '_T' and FACILITY_TYPE = '_T'
  group by level, code, FACILITY_DOM
)
select
  t.level, t.code, y.year,
  cast(coalesce(max(case when c.domain = '_T' then c.facilities end), 0) as int) as facilities,
  cast(coalesce(max(case when c.domain = 'A' then c.facilities end), 0) as int) as services,
  cast(coalesce(max(case when c.domain = 'B' then c.facilities end), 0) as int) as shops,
  cast(coalesce(max(case when c.domain = 'C' then c.facilities end), 0) as int) as education,
  cast(coalesce(max(case when c.domain = 'D' then c.facilities end), 0) as int) as health,
  cast(coalesce(max(case when c.domain = 'E' then c.facilities end), 0) as int) as transport,
  cast(coalesce(max(case when c.domain = 'F' then c.facilities end), 0) as int)
    as sports_leisure_culture,
  cast(coalesce(max(case when c.domain = 'G' then c.facilities end), 0) as int) as tourism
from territories t
cross join (select distinct year from silver) y
left join counted c on c.level = t.level and c.code = t.code
group by t.level, t.code, y.year
"""


def melodi(source: str, name: str, gold_sql: str) -> dict:
    return {
        "source": source,
        "inputs": {"rows": {"member": f"{name}_data.csv", "sep": ";"}},
        "silver": SILVER_SQL,
        "gold": gold_sql,
    }


THEMES = {
    "income": melodi("insee-filosofi", "DS_FILOSOFI_CC_2023", INCOME_GOLD),
    "population": melodi("insee-rp-population", "DS_RP_POPULATION_PRINC_2023", POPULATION_GOLD),
    "employment": melodi("insee-rp-emploi", "DS_RP_EMPLOI_LR_PRINC_2023", EMPLOYMENT_GOLD),
    "housing": melodi("insee-rp-logement", "DS_RP_LOGEMENT_PRINC_2023", HOUSING_GOLD),
    "facilities": melodi("insee-bpe", "DS_BPE_2025", FACILITIES_GOLD),
}
