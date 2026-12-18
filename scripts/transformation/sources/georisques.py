"""LEM-21: clay shrink-swell exposure (RGA 2026) and Géorisques seismic zoning + flood TRI.

Complements `sources/gaspar.py` (`risks`):
- `clay_risk`: buildings exposed to clay shrink-swell (retrait-gonflement des argiles)
  per commune from the 2026 ClimaScore/BRGM bulk CSV (`rga`).
- `seismic_tri`: regulatory seismic zoning (1-5) and Territories at Significant Risk
  of Flooding (TRI) per commune from the Géorisques batch API (`georisques`).

Everything is at commune level. The self-check is in `tests/test_georisques.py`.
"""

CLAY_SILVER_SQL = """
select
  'commune' as level,
  c.commune_code as code,
  2026 as year,
  try_cast(r.nb_batiments as int) as buildings,
  try_cast(r.part_batiments_exposition_forte_pct as double) as high_exposure_pct,
  try_cast(r.part_batiments_exposition_moyenne_pct as double) as medium_exposure_pct,
  try_cast(r.part_batiments_exposition_faible_pct as double) as low_exposure_pct,
  try_cast(r.part_batiments_exposition_nulle_pct as double) as no_exposure_pct,
  r.classe_exposition_commune as exposure_class,
  r.code_insee as source_code,
  case
    when r.code_insee is null then 'missing_commune'
    when c.source_code is null then 'out_of_cog'
    when c.source_code <> c.commune_code then 'former_code'
  end as exclusion
from rows r
left join codes c on c.source_code = r.code_insee
"""

CLAY_GOLD_SQL = """
select
  level,
  code,
  year,
  buildings,
  high_exposure_pct,
  medium_exposure_pct,
  low_exposure_pct,
  no_exposure_pct,
  exposure_class
from silver
where exclusion is null
"""

SEISMIC_TRI_SILVER_SQL = """
with records as (
  select
    'seismic' as register,
    code_insee as source_code,
    try_cast(code_zone as int) as seismic_zone,
    zone_sismicite as seismic_label,
    cast(null as string) as tri_code
  from seismic
  union all
  select
    'tri' as register,
    code_insee as source_code,
    cast(null as int) as seismic_zone,
    cast(null as string) as seismic_label,
    code_national_tri as tri_code
  from tri
)
select
  'commune' as level,
  c.commune_code as code,
  2026 as year,
  r.register,
  r.seismic_zone,
  r.seismic_label,
  r.tri_code,
  r.source_code,
  case
    when r.source_code is null then 'missing_commune'
    when c.source_code is null then 'out_of_cog'
  end as exclusion
from records r
left join codes c on c.source_code = r.source_code
"""

SEISMIC_TRI_GOLD_SQL = """
with communes as (
  select distinct commune_code as code from codes
),
kept as (
  select * from silver where exclusion is null
)
select
  'commune' as level,
  t.code,
  2026 as year,
  max(case when k.register = 'seismic' then k.seismic_zone end) as seismic_zone,
  max(case when k.register = 'seismic' then k.seismic_label end) as seismic_label,
  coalesce(max(case when k.register = 'tri' then true end), false) as in_flood_tri,
  cast(count(distinct case when k.register = 'tri' then k.tri_code end) as int) as tri_count
from communes t
left join kept k on k.code = t.code
group by t.code
"""

THEMES = {
    "clay_risk": {
        "source": "rga",
        "inputs": {"rows": {}},
        "silver": CLAY_SILVER_SQL,
        "gold": CLAY_GOLD_SQL,
    },
    "seismic_tri": {
        "source": "georisques",
        "inputs": {
            "seismic": {"dataset": "georisques-zonage-sismique"},
            "tri": {"dataset": "georisques-tri"},
        },
        "silver": SEISMIC_TRI_SILVER_SQL,
        "gold": SEISMIC_TRI_GOLD_SQL,
    },
}
