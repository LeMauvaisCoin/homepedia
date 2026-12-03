"""LEM-18: radon potential per commune (IRSN zoning, order of 27 June 2018).

Run by `spark_job.py` on Databricks (`submit_job.py radon`). The file is one row per
commune or municipal arrondissement and its class: 1 (low), 2 (low, with
geological factors that ease the transfer to buildings) or 3 (significant).
- silver: one row per line, the commune code padded to five characters;
- gold: one row per territory and its class.

A class cannot be summed: a former commune code is excluded (`former_code`)
rather than merged, and no other level is computed. The self-check is in
`tests/test_radon.py`.
"""

# The file drops the leading zero of a code (`9313`). `year` is the year of the file.
SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  2019 as year,
  try_cast(r.classe_potentiel as int) as radon_class,
  r.source_code,
  case
    when c.source_code is null then 'out_of_cog'
    when c.territory_code <> r.source_code then 'former_code'
  end as exclusion
from (
  -- The file gives Sada the code of its neighbour Chiconi (97605): Sada is 97616.
  select *,
    case when insee_com = '97605' and lower(nom_comm) = 'sada' then '97616'
      else lpad(insee_com, 5, '0')
    end as source_code
  from rows
) r
left join codes c on c.source_code = r.source_code
"""

# A code given twice (Saint-Pierre-et-Miquelon, outside the COG) keeps its highest class.
GOLD_SQL = """
select level, code, year, max(radon_class) as radon_class
from silver
where exclusion is null
group by level, code, year
"""

THEMES = {
    "radon": {
        "source": "radon",
        "inputs": {"rows": {"sep": ";"}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
