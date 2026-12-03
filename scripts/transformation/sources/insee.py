"""LEM-18: INSEE themes read from the Melodi files (Filosofi, census, BPE, businesses).

Run by `spark_job.py` on Databricks (`submit_job.py income`, `population`, `employment`,
`housing`, `facilities`, `businesses`, `business_creations`). A Melodi file is
one observation per row: a territory (`GEO`, `GEO_OBJECT`), a year, a few
dimensions and a value. INSEE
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
where (r.GEO_OBJECT in ('COM', 'ARM', 'DEP', 'REG') or (r.GEO_OBJECT = 'FRANCE' and r.GEO = 'F'))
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

# `cell` is measure|activity. A count INSEE merged into a neighbouring commune
# (`OBS_STATUS` K) has no value and stays null, and the neighbour (`W`) holds
# the total of both: not its own count, so null too. The file starts in 2014:
# the last five years are published, the silver keeps them all.
BUSINESSES_GOLD = """
select level, code, year,
  cast(max(case when cell = 'LEGAL_UNIT|_T' then counted end) as int) as legal_units,
  cast(max(case when cell = 'UNIT_LOC|_T' then counted end) as int) as establishments,
  cast(max(case when cell = 'UNIT_LOC|BE' then counted end) as int) as industry,
  cast(max(case when cell = 'UNIT_LOC|FZ' then counted end) as int) as construction,
  cast(max(case when cell = 'UNIT_LOC|GI' then counted end) as int) as trade_transport_hospitality,
  cast(max(case when cell = 'UNIT_LOC|JZ' then counted end) as int) as information_communication,
  cast(max(case when cell = 'UNIT_LOC|KZ' then counted end) as int) as finance_insurance,
  cast(max(case when cell = 'UNIT_LOC|LZ' then counted end) as int) as real_estate,
  cast(max(case when cell = 'UNIT_LOC|MN' then counted end) as int) as business_services,
  cast(max(case when cell = 'UNIT_LOC|OQ' then counted end) as int) as public_education_health,
  cast(max(case when cell = 'UNIT_LOC|RU' then counted end) as int) as other_services
from (
  select *, concat_ws('|', SIDE_MEASURE, ACTIVITY) as cell,
    case when OBS_STATUS = 'W' then null else value end as counted
  from silver
) cells
where exclusion is null and year >= 2020
group by level, code, year
"""

# `cell` is measure|legal form, all activities together. Legal form 10 is the
# sole proprietorship, micro-entrepreneurs included.
CREATIONS_GOLD = """
select level, code, year,
  cast(max(case when cell = 'BURE|_T' then counted end) as int) as business_creations,
  cast(max(case when cell = 'BURE|10' then counted end) as int) as sole_proprietor_creations,
  cast(max(case when cell = 'UNIT_LOC_BURE|_T' then counted end) as int) as establishment_creations
from (
  select *, concat_ws('|', SIDE_MEASURE, LEGAL_FORM) as cell,
    case when OBS_STATUS = 'W' then null else value end as counted
  from silver
) cells
where exclusion is null and ACTIVITY = '_T' and year >= 2021
group by level, code, year
"""


def melodi(source: str, name: str, gold_sql: str, only: str = "") -> dict:
    """`only` narrows the silver of a file too large to keep whole."""
    return {
        "source": source,
        "inputs": {"rows": {"member": f"{name}_data.csv", "sep": ";"}},
        "silver": SILVER_SQL + only,
        "gold": gold_sql,
    }


THEMES = {
    "income": melodi("insee-filosofi", "DS_FILOSOFI_CC_2023", INCOME_GOLD),
    "population": melodi("insee-rp-population", "DS_RP_POPULATION_PRINC_2023", POPULATION_GOLD),
    "employment": melodi("insee-rp-emploi", "DS_RP_EMPLOI_LR_PRINC_2023", EMPLOYMENT_GOLD),
    "housing": melodi("insee-rp-logement", "DS_RP_LOGEMENT_PRINC_2023", HOUSING_GOLD),
    "facilities": melodi("insee-bpe", "DS_BPE_2025", FACILITIES_GOLD),
    "businesses": melodi("insee-side-stocks", "DS_SIDE_STOCKS_COM_2024", BUSINESSES_GOLD),
    # 49 million commune rows by activity and legal form: the silver keeps the
    # rows of all activities together, about a tenth.
    "business_creations": melodi(
        "insee-side-crea", "DS_SIDE_CREA_COM_2025", CREATIONS_GOLD, "and r.ACTIVITY = '_T'"
    ),
}
