"""LEM-19: DVF sales, from the bronze file to silver mutations and gold indicators.

Run by `spark_job.py` on Databricks (`submit_job.py sales`):
- silver: one row per `id_mutation`, with the reason it is excluded or the
  dwelling, price and surface it is counted with;
- gold: counts and price quantiles per territory, year, dwelling and sale type.

The self-check in `tests/test_dvf.py` runs both queries with DuckDB.
"""

# `rows` is the DVF file with every column as text; `codes` maps each accepted
# commune code (current, arrondissement or former) to its territory.
SILVER_SQL = """
with lines as (
  select
    id_mutation, date_mutation, numero_disposition, nature_mutation, code_commune, type_local,
    try_cast(valeur_fonciere as double) as price,
    try_cast(surface_reelle_bati as double) as surface,
    concat_ws('|',
      coalesce(id_parcelle, ''), coalesce(surface_reelle_bati, ''),
      coalesce(nombre_pieces_principales, ''), coalesce(lot1_numero, ''),
      coalesce(lot2_numero, ''), coalesce(lot3_numero, ''), coalesce(lot4_numero, ''),
      coalesce(lot5_numero, ''), coalesce(adresse_numero, ''), coalesce(adresse_nom_voie, '')
    ) as dwelling,
    concat_ws('|',
      coalesce(code_nature_culture, ''), coalesce(code_nature_culture_speciale, ''),
      coalesce(surface_terrain, '')
    ) as land_use
  from rows
),
-- DGFiP repeats a dwelling once per land use of its parcel: those repeats fold
-- into one dwelling. The same dwelling twice on the same land use is ambiguous
-- (one dwelling or two identical ones) and is excluded below.
repeats as (
  select id_mutation, type_local, dwelling, land_use, count(*) as n, max(surface) as surface
  from lines
  where type_local in ('Maison', 'Appartement')
  group by id_mutation, type_local, dwelling, land_use
),
dwellings as (
  select
    id_mutation,
    count(distinct case when type_local = 'Maison' then dwelling end) as houses,
    max(case when type_local = 'Maison' then n end) as house_repeats,
    max(case when type_local = 'Maison' then surface end) as house_surface,
    count(distinct case when type_local = 'Appartement' then dwelling end) as flats,
    max(case when type_local = 'Appartement' then n end) as flat_repeats,
    max(case when type_local = 'Appartement' then surface end) as flat_surface
  from repeats
  group by id_mutation
),
mutations as (
  select
    id_mutation,
    min(date_mutation) as date_mutation,
    min(nature_mutation) as nature,
    count(distinct code_commune) as communes,
    min(code_commune) as source_code,
    count(distinct numero_disposition) as dispositions,
    count(distinct price) as prices,
    min(price) as price,
    sum(case when type_local not in ('Maison', 'Appartement', 'Dépendance') then 1 else 0 end)
      as other_premises
  from lines
  group by id_mutation
),
described as (
  select
    m.id_mutation, m.date_mutation, m.nature, m.communes, m.source_code, m.dispositions,
    m.prices, m.price,
    c.territory_level, c.territory_code, c.commune_code, c.departement_code, c.region_code,
    case
      when coalesce(d.houses, 0) = 1 and coalesce(d.flats, 0) = 0 and m.other_premises = 0
        then 'Maison'
      when coalesce(d.flats, 0) = 1 and coalesce(d.houses, 0) = 0 and m.other_premises = 0
        then 'Appartement'
    end as dwelling_type,
    coalesce(d.houses, 0) + coalesce(d.flats, 0) as dwellings,
    coalesce(d.house_repeats, d.flat_repeats) as repeats,
    coalesce(d.house_surface, d.flat_surface, 0) as surface,
    -- nullif: Spark in ANSI mode fails on a division by zero.
    m.price / nullif(coalesce(d.house_surface, d.flat_surface, 0), 0) as price_m2
  from mutations m
  left join dwellings d on d.id_mutation = m.id_mutation
  left join codes c on c.source_code = m.source_code
)
select
  id_mutation,
  date_mutation,
  cast(substr(date_mutation, 1, 4) as int) as year,
  case when nature = 'Vente' then 'Vente' else 'VEFA' end as sale_type,
  dwelling_type,
  price,
  surface,
  price_m2,
  source_code, territory_level, territory_code, commune_code, departement_code, region_code,
  -- First reason that applies, in this order: counts per reason add up to the total.
  case
    when communes <> 1 then 'multi_commune'
    when territory_code is null then 'out_of_cog'
    -- `_` stands for the apostrophes of the off-plan sale: Spark and DuckDB do not
    -- escape a quote the same way.
    when nature <> 'Vente' and nature not like 'Vente en l_état futur d_achèvement'
      then 'not_a_sale'
    when dispositions > 1 then 'multi_disposition'
    when prices <> 1 then 'missing_or_multiple_price'
    when price < 1000 then 'symbolic_price'
    when dwelling_type is not null and repeats > 1 then 'ambiguous_repeat'
    when dwelling_type is null and dwellings > 0 then 'multi_unit_or_mixed'
    when dwelling_type is null then 'not_residential'
    when surface < 9 or surface > 1000 then 'surface_out_of_range'
    when price_m2 < 200 or price_m2 > 35000 then 'price_m2_out_of_range'
  end as exclusion
from described
"""

# Every level is aggregated from the mutations themselves, never from the
# medians of a finer level. Below 5 sales the median is not published; the
# quartiles need 15.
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
  level, code, year, dwelling_type, sale_type,
  count(*) as sales_count,
  case when count(*) >= 5
    then percentile_cont(0.5) within group (order by price_m2) end as median_price_m2,
  case when count(*) >= 15
    then percentile_cont(0.25) within group (order by price_m2) end as q25_price_m2,
  case when count(*) >= 15
    then percentile_cont(0.75) within group (order by price_m2) end as q75_price_m2,
  case when count(*) >= 5
    then percentile_cont(0.5) within group (order by price) end as median_price,
  case when count(*) >= 5
    then percentile_cont(0.5) within group (order by surface) end as median_surface
from scoped
group by level, code, year, dwelling_type, sale_type
"""

THEMES = {
    "sales": {"source": "dvf", "inputs": {"rows": {}}, "silver": SILVER_SQL, "gold": GOLD_SQL}
}
