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
    nullif(trim(code_insee), '') as source_code,
    try_cast(code_zone as int) as seismic_zone,
    nullif(trim(zone_sismicite), '') as seismic_label,
    cast(null as string) as tri_code
  from seismic
  union all
  select
    'tri' as register,
    nullif(trim(code_insee), '') as source_code,
    cast(null as int) as seismic_zone,
    cast(null as string) as seismic_label,
    nullif(trim(code_national_tri), '') as tri_code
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
    when r.register = 'seismic'
      and (
        r.seismic_zone is null
        or r.seismic_zone not between 1 and 5
        or r.seismic_label is null
      ) then 'invalid_seismic'
    when r.register = 'tri' and r.tri_code is null then 'missing_tri_code'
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
),
seismic_ranked as (
  select
    code,
    seismic_zone,
    seismic_label,
    row_number() over (
      partition by code
      order by seismic_zone desc, seismic_label desc
    ) as rn
  from kept
  where register = 'seismic'
),
tri_counts as (
  select
    code,
    cast(count(distinct tri_code) as int) as tri_count
  from kept
  where register = 'tri'
  group by code
)
select
  'commune' as level,
  t.code,
  2026 as year,
  s.seismic_zone,
  s.seismic_label,
  coalesce(tr.tri_count, 0) > 0 as in_flood_tri,
  coalesce(tr.tri_count, 0) as tri_count
from communes t
left join seismic_ranked s on s.code = t.code and s.rn = 1
left join tri_counts tr on tr.code = t.code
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
