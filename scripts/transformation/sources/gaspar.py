"""LEM-18: natural and technological risks per commune, from the GASPAR extract.

Run by `spark_job.py` on Databricks (`submit_job.py risks`). GASPAR is the register of the
risk procedures of the State, four tables of which are read:
- `catnat`: natural disaster orders since 1982, one row per order, commune and
  hazard;
- `pprn`: natural risk prevention plans, one row per plan and commune;
- `azi`: flood zone atlases, one row per atlas and commune;
- `ddrm`: the major risks each commune is listed under by its prefecture.

- silver: the four tables stacked as records (register, commune, record, risk);
- gold: one row per commune of the COG, counts and flags. A commune absent
  from a register has no record in it: true zeros.

A former commune code is counted in the commune that now holds it. Everything
is at commune level: an order names a commune, never an arrondissement nor a
parcel. The self-check is in `tests/test_gaspar.py`.
"""

# `year` is the year of the extract; `event_year` the year a disaster started
# or a plan was approved.
SILVER_SQL = """
with records as (
  select 'catnat' as register, code_commune as source_code, id_gaspar as record,
    num_risque_jo as risk, cast(null as string) as state, date_debut as event_date
  from catnat
  union all
  select 'pprn', CODE_INSEE_COMMUNE, CODE_PROCEDURE, CODE_RISQUE_2, LIBELLE_ETAT, APPROBATION
  from pprn
  union all
  select 'azi', cod_commune, id_gaspar, '11', cast(null as string), dat_diffusion
  from azi
  union all
  select 'ddrm', cod_commune, cast(null as string), num_risque, cast(null as string),
    cast(null as string)
  from ddrm_risq
)
select
  'commune' as level,
  c.commune_code as code,
  2026 as year,
  r.register, r.record, r.risk, r.state,
  try_cast(substr(r.event_date, 1, 4) as int) as event_year,
  r.source_code,
  case
    when r.source_code is null then 'missing_commune'
    when c.source_code is null then 'out_of_cog'
  end as exclusion
from records r
left join codes c on c.source_code = r.source_code
"""

# An order covers several hazards: it counts once per hazard. Floods are
# ICB (flood and mudflow), IRN (rising water table), COB (mudflow) and LVT
# (torrential lava); ground movements MVT, GLT, EFA, ECB, GET and GER.
GOLD_SQL = """
with communes as (
  select distinct commune_code as code from codes
),
kept as (
  select *, concat(record, '|', risk) as hazard from silver where exclusion is null
)
select
  'commune' as level,
  t.code,
  2026 as year,
  cast(count(distinct case when k.register = 'catnat' then k.hazard end) as int)
    as disaster_orders,
  cast(count(distinct case
    when k.register = 'catnat' and k.risk in ('ICB', 'IRN', 'COB', 'LVT') then k.hazard
  end) as int) as flood_orders,
  cast(count(distinct case when k.register = 'catnat' and k.risk = 'SEC' then k.hazard end)
    as int) as drought_orders,
  cast(count(distinct case
    when k.register = 'catnat' and k.risk in ('MVT', 'GLT', 'EFA', 'ECB', 'GET', 'GER')
      then k.hazard
  end) as int) as ground_movement_orders,
  max(case when k.register = 'catnat' then k.event_year end) as last_disaster_year,
  cast(count(distinct case
    when k.register = 'pprn' and k.state = 'Opposable' then k.record
  end) as int) as prevention_plans,
  cast(count(distinct case
    when k.register = 'pprn' and k.state = 'Opposable' and k.risk = '11' then k.record
  end) as int) as flood_prevention_plans,
  coalesce(max(case when k.register = 'azi' then true end), false) as in_flood_atlas,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '11' then true end), false)
    as flood_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '12' then true end), false)
    as ground_movement_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '13' then true end), false)
    as earthquake_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '16' then true end), false)
    as wildfire_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '21' then true end), false)
    as industrial_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '22' then true end), false)
    as nuclear_risk,
  coalesce(max(case when k.register = 'ddrm' and k.risk = '23' then true end), false)
    as dam_failure_risk
from communes t
left join kept k on k.code = t.code
group by t.code
"""


def table(name: str) -> dict:
    # The extract dates its files: `plan` fills `{date}` from the collected version.
    return {"member": name + "_gaspar_{date}.csv", "sep": ";"}


THEMES = {
    "risks": {
        "source": "gaspar",
        "inputs": {name: table(name) for name in ("catnat", "pprn", "azi", "ddrm_risq")},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
