"""LEM-18: energy labels of dwellings, from the ADEME DPE of existing dwellings.

Run by `spark_job.py` on Databricks (`submit_job.py energy`). The bronze is one file per
région, one row per energy performance diagnosis (DPE) made since July 2021.
- silver: one row per diagnosis, with the reason it is excluded or the
  territory and dwelling type it is counted with;
- gold: diagnoses per label and median consumption, per territory and
  dwelling type.

A diagnosis is made when a dwelling is sold or let: the counts describe the
diagnosed stock, not every dwelling. The self-check is in
`tests/test_dpe.py`.
"""

# The BAN writes a former commune as `old 50602`: the prefix is dropped and
# the code resolved like any former code.
SILVER_SQL = """
with diagnoses as (
  select
    numero_dpe, date_etablissement_dpe, type_batiment, etiquette_dpe,
    try_cast(conso_5_usages_par_m2_ep as double) as primary_energy_m2,
    trim(replace(code_insee_ban, 'old', '')) as source_code
  from rows
),
replaced as (
  select distinct numero_dpe_remplace as numero_dpe from rows
  where numero_dpe_remplace is not null
)
select
  d.numero_dpe,
  d.date_etablissement_dpe,
  2026 as year,
  case d.type_batiment when 'maison' then 'Maison' when 'appartement' then 'Appartement' end
    as dwelling_type,
  d.etiquette_dpe as label,
  d.primary_energy_m2,
  d.source_code,
  c.territory_level, c.territory_code, c.commune_code, c.departement_code, c.region_code,
  -- First reason that applies, in this order: counts per reason add up to the total.
  case
    when r.numero_dpe is not null then 'replaced'
    when d.type_batiment not in ('maison', 'appartement') then 'whole_building'
    when d.source_code is null then 'missing_commune'
    when c.source_code is null then 'out_of_cog'
  end as exclusion
from diagnoses d
left join replaced r on r.numero_dpe = d.numero_dpe
left join codes c on c.source_code = d.source_code
"""

# Every level is aggregated from the diagnoses themselves. Below 5 diagnoses
# the median is not published.
GOLD_SQL = """
with kept as (
  select * from silver where exclusion is null
),
scoped as (
  select 'arrondissement' as level, territory_code as code, kept.* from kept
  where territory_level = 'arrondissement'
  union all
  select 'commune', commune_code, kept.* from kept
  union all
  select 'departement', departement_code, kept.* from kept
  union all
  select 'region', region_code, kept.* from kept
  union all
  select 'national', 'FR', kept.* from kept
)
select
  level, code, year, dwelling_type,
  cast(count(*) as int) as diagnoses,
  cast(sum(case when label = 'A' then 1 else 0 end) as int) as label_a,
  cast(sum(case when label = 'B' then 1 else 0 end) as int) as label_b,
  cast(sum(case when label = 'C' then 1 else 0 end) as int) as label_c,
  cast(sum(case when label = 'D' then 1 else 0 end) as int) as label_d,
  cast(sum(case when label = 'E' then 1 else 0 end) as int) as label_e,
  cast(sum(case when label = 'F' then 1 else 0 end) as int) as label_f,
  cast(sum(case when label = 'G' then 1 else 0 end) as int) as label_g,
  case when count(*) >= 5
    then percentile_cont(0.5) within group (order by primary_energy_m2) end
    as median_primary_energy_m2
from scoped
group by level, code, year, dwelling_type
"""

THEMES = {
    "energy": {
        "source": "dpe",
        "inputs": {"rows": {"dataset": "ademe-dpe03existant"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
