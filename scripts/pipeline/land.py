"""LEM-18: land of the communes: coastal erosion decree and CORINE Land Cover.

Run by `job.py` on Databricks (`run.py coastline`, `land_cover`).

`coastline`: the communes listed by decree 2026-95, which must adapt their
planning to the retreat of the coastline. One row per listed commune.
- silver: the list, the commune resolved in the COG;
- gold: every commune of the COG, listed or not.

`land_cover`: hectares per commune and land cover class (SDES, from CORINE
Land Cover), one file for mainland France and one for the overseas
departments, in the communes of 2010. The last vintage is 2018.
- silver: the rows of every vintage, the commune resolved in the COG;
- gold: 2018, every level summed from the communes. A commune of 2010 since
  merged is counted in the commune that now holds it.

The overseas file has a class 9, land with no data (most of French Guiana).
A commune with land in it is excluded as `not_covered`, not published as
zero hectares, and so is every level that holds it. A negative class 9
(97405 in 2018) is a source error, not land.

The self-check is in `tests/test_supply_environment.py`.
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

# Each file has rows of types and units under its header: they have no year.
# The overseas file names its columns twice, the short names in a row.
LAND_COVER_SILVER = """
with lines as (
  select Code_Insee_de_la_commune as source_code, Mill_sime as vintage,
    Base_de_donn_es______label as base,
    Superficie_du_poste_1___Territoires_artificialis_s__en_ha_ as artificial,
    Superficie_du_poste_2___Territoires_agricoles__en_ha_ as agricultural,
    Superficie_du_poste_3___For_ts_et_milieux_semi_naturels__en_ha_ as forest,
    Superficie_du_poste_4___Zones_humides__en_ha_ as wetland,
    Superficie_du_poste_5___Surfaces_en_eau__en_ha_ as water,
    null as no_data
  from mainland
  union all
  select Code_Insee_de_la_commune, Mill_sime, Base_de_donn_es______label,
    Superficie_du_poste_1___Territoires_artificialis_s__en_ha_,
    Superficie_du_poste_2___Territoires_agricoles__en_ha_,
    Superficie_du_poste_3___For_ts_et_milieux_semi_naturels__en_ha_,
    Superficie_du_poste_4___Zones_humides__en_ha_,
    Superficie_du_poste_5___Surfaces_en_eau__en_ha_,
    Superficie_du_poste_9___Pas_de_donn_e__en_ha_
  from overseas
)
select
  c.territory_level as level,
  c.territory_code as code,
  cast(l.vintage as int) as year,
  l.base,
  try_cast(l.artificial as decimal(18, 4)) as artificial_ha,
  try_cast(l.agricultural as decimal(18, 4)) as agricultural_ha,
  try_cast(l.forest as decimal(18, 4)) as forest_ha,
  try_cast(l.wetland as decimal(18, 4)) as wetland_ha,
  try_cast(l.water as decimal(18, 4)) as water_ha,
  try_cast(l.no_data as decimal(18, 4)) as no_data_ha,
  c.departement_code, c.region_code,
  l.source_code,
  case
    when c.source_code is null then 'out_of_cog'
    when try_cast(l.no_data as decimal(18, 4)) > 0 then 'not_covered'
  end as exclusion
from lines l
left join codes c on c.source_code = l.source_code
where try_cast(l.vintage as int) is not null
"""

# A level that holds a commune not covered is left out, not summed without it.
LAND_COVER_GOLD = """
with kept as (
  select * from silver where exclusion is null and year = 2018
),
gaps as (
  select departement_code, region_code from silver
  where exclusion = 'not_covered' and year = 2018
),
placed as (
  select level, code, artificial_ha, agricultural_ha, forest_ha, wetland_ha, water_ha from kept
  union all
  select 'departement', departement_code, artificial_ha, agricultural_ha, forest_ha,
    wetland_ha, water_ha
  from kept k
  where not exists (select 1 from gaps g where g.departement_code = k.departement_code)
  union all
  select 'region', region_code, artificial_ha, agricultural_ha, forest_ha, wetland_ha, water_ha
  from kept k
  where not exists (select 1 from gaps g where g.region_code = k.region_code)
  union all
  select 'national', 'FR', artificial_ha, agricultural_ha, forest_ha, wetland_ha, water_ha
  from kept
  where not exists (select 1 from gaps)
)
select level, code, 2018 as year,
  cast(round(sum(artificial_ha), 2) as decimal(12, 2)) as artificial_ha,
  cast(round(sum(agricultural_ha), 2) as decimal(12, 2)) as agricultural_ha,
  cast(round(sum(forest_ha), 2) as decimal(12, 2)) as forest_ha,
  cast(round(sum(wetland_ha), 2) as decimal(12, 2)) as wetland_ha,
  cast(round(sum(water_ha), 2) as decimal(12, 2)) as water_ha
from placed
group by level, code
"""

THEMES = {
    "coastline": {
        "source": "trait-de-cote",
        "inputs": {"rows": {}},
        "silver": COASTLINE_SILVER,
        "gold": COASTLINE_GOLD,
    },
    "land_cover": {
        "source": "corine",
        "inputs": {
            "mainland": {"file": "clc_communes_metropole_5.csv", "sep": ";"},
            "overseas": {
                "file": "clc_communes_drom_5.zip",
                "member": "clcdom_etat_com_n1.csv",
                "sep": ";",
            },
        },
        "silver": LAND_COVER_SILVER,
        "gold": LAND_COVER_GOLD,
    },
}
