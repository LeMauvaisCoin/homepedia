"""LEM-18: addresses per territory (Base Adresse Nationale, December 2026).

Run by `spark_job.py` on Databricks (`submit_job.py addresses`). The source has one row per
address position: 26 million rows, and 30,000 addresses given twice.
- silver: one row per street of a commune, its addresses counted once and
  those the commune has certified;
- gold: addresses, streets and certified addresses at every level, summed
  from the communes.

A street has no identifier of its own in a fifth of the rows (`id_fantoir`
is empty): it is read from the address identifier, `<commune>_<street>_<number>`.

The self-check is in `tests/test_ban.py`.
"""

SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  2026 as year,
  r.street,
  r.addresses,
  r.certified_addresses,
  c.commune_code, c.departement_code, c.region_code,
  r.code_insee as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from (
  select
    code_insee,
    concat(split_part(id, '_', 1), '_', split_part(id, '_', 2)) as street,
    cast(count(distinct id) as int) as addresses,
    cast(count(distinct case when certification_commune = '1' then id end) as int)
      as certified_addresses
  from rows
  group by code_insee, concat(split_part(id, '_', 1), '_', split_part(id, '_', 2))
) r
left join codes c on c.source_code = r.code_insee
"""

# Paris, Lyon and Marseille are given by arrondissement: a row at commune
# level for one of them would be counted twice in the levels above. A street
# that crosses two arrondissements counts once in each, so twice in its commune.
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
  select level, code, addresses, certified_addresses from kept
  union all
  select 'commune', commune_code, addresses, certified_addresses
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, addresses, certified_addresses from base
  union all
  select 'region', region_code, addresses, certified_addresses from base
  union all
  select 'national', 'FR', addresses, certified_addresses from base
)
select level, code, 2026 as year,
  cast(sum(addresses) as int) as addresses,
  cast(count(*) as int) as streets,
  cast(sum(certified_addresses) as int) as certified_addresses
from placed
group by level, code
"""

THEMES = {
    "addresses": {
        "source": "ban",
        "inputs": {"rows": {"sep": ";"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
