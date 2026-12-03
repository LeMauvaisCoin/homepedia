"""LEM-18: fibre coverage per commune (Arcep, second quarter of 2026).

Run by `spark_job.py` on Databricks (`submit_job.py fibre`). The source is a shapefile, of
which only the attribute table is read: one row per commune or municipal
arrondissement, its premises and those a fibre network can connect.
- silver: one row per territory, typed, the commune resolved in the COG;
- gold: premises and connectable premises at every level, summed from the
  communes. The rate is computed when read: the `couv` column is a class.

The self-check is in `tests/test_arcep.py`.
"""

# The number of premises is an estimate, with decimals for 3,341 communes.
SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  2026 as year,
  try_cast(r.Locaux as decimal(18, 6)) as premises,
  cast(try_cast(r.ftth as double) as int) as fibre_premises,
  c.commune_code, c.departement_code, c.region_code,
  r.INSEE_COM as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.INSEE_COM
"""

# Paris, Lyon and Marseille are given by arrondissement: a row at commune
# level for one of them would be counted twice in the levels above.
GOLD_SQL = """
with kept as (
  select * from silver where exclusion is null
),
base as (
  select * from kept
  where level = 'arrondissement' or code not in (
    select commune_code from kept where level = 'arrondissement'
  )
),
placed as (
  select level, code, premises, fibre_premises from kept
  union all
  select 'commune', commune_code, premises, fibre_premises
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, premises, fibre_premises from base
  union all
  select 'region', region_code, premises, fibre_premises from base
  union all
  select 'national', 'FR', premises, fibre_premises from base
)
select level, code, 2026 as year,
  cast(round(sum(premises)) as int) as premises,
  cast(sum(fibre_premises) as int) as fibre_premises
from placed
group by level, code
"""

THEMES = {
    "fibre": {
        "source": "arcep-fibre",
        # The table is in Latin-1, whatever its `.cpg` file says.
        "inputs": {"rows": {"member": "communes_2026T2.dbf", "encoding": "latin-1"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
