"""LEM-18: condominiums per territory, from the national register (RNIC, Anah).

Run by `spark_job.py` on Databricks (`submit_job.py condominiums`). The daily extract is
one row per registered condominium, with its address, its lots and its
manager. The extract of 27 November 2026 was collected once (`docs/bronze.md`).
- silver: one row per line, its commune resolved in the COG, each
  exclusion with its reason;
- gold: condominiums and dwelling lots at every level, counted from the
  registrations.

Registration is mandatory but declarative: an unregistered condominium is
missing, and the lots are those its manager declared. The self-check is in
`tests/test_rnic.py`.
"""

# `code_officiel_arrondissement_commune` is the arrondissement in Paris, Lyon
# and Marseille and the commune elsewhere; `commune` fills its few gaps.
SILVER_SQL = """
with numbered as (
  select r.*,
    coalesce(r.code_officiel_arrondissement_commune, r.commune) as source_code,
    row_number() over (
      partition by r.numero_immatriculation order by r.numero_immatriculation
    ) as occurrence
  from rows r
)
select
  c.territory_level as level,
  c.territory_code as code,
  2026 as year,
  n.numero_immatriculation as registration,
  try_cast(n.nombre_total_lots as int) as lots,
  try_cast(n.nombre_lots_habitation as int) as dwelling_lots,
  n.periode_construction as built,
  n.type_syndic as manager,
  n.mandat_en_cours as mandate,
  c.commune_code, c.departement_code, c.region_code,
  n.source_code,
  case
    when n.occurrence > 1 then 'duplicate'
    when n.source_code is null then 'missing_commune'
    when c.source_code is null then 'out_of_cog'
  end as exclusion
from numbered n
left join codes c on c.source_code = n.source_code
"""

# Registration is mandatory: a commune of the COG without a registration gets
# its row, with true zeros. The register writes a construction period in two ways (`Avant 1949`,
# `AVANT_1949`). Without a current mandate: none declared, or an expired one,
# whether or not a successor is declared (its mandate has not started).
GOLD_SQL = """
with kept as (
  select *,
    case when upper(built) like 'AVANT_1949' then 1 else 0 end as old,
    case when mandate like 'Pas de mandat%' or mandate like 'Mandat expir%' then 1 else 0 end
      as unmanaged
  from silver where exclusion is null
),
placed as (
  select level, code, dwelling_lots, old, unmanaged from kept
  union all
  select 'commune', commune_code, dwelling_lots, old, unmanaged
  from kept where level = 'arrondissement'
  union all
  select 'departement', departement_code, dwelling_lots, old, unmanaged from kept
  union all
  select 'region', region_code, dwelling_lots, old, unmanaged from kept
  union all
  select 'national', 'FR', dwelling_lots, old, unmanaged from kept
),
territories as (
  select distinct territory_level as level, territory_code as code from codes
  where source_code = territory_code
  union
  select distinct level, code from placed
)
select t.level, t.code, 2026 as year,
  cast(count(p.code) as int) as condominiums,
  cast(coalesce(sum(p.dwelling_lots), 0) as int) as dwelling_lots,
  cast(count(case when p.dwelling_lots >= 50 then 1 end) as int) as large_condominiums,
  cast(coalesce(sum(p.old), 0) as int) as built_before_1949,
  cast(coalesce(sum(p.unmanaged), 0) as int) as without_manager
from territories t
left join placed p on p.level = t.level and p.code = t.code
group by t.level, t.code
"""

THEMES = {
    "condominiums": {
        "source": "rnic",
        "inputs": {
            "rows": {
                "key": "raw/registre-national-dimmatriculation-des-coproprietes/"
                "3ea8e2c3-0038-464a-b17e-cd5c91f65ce2/20261127-rnc-data-gouv-with-qpv.csv",
                "multiline": True,
            }
        },
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
