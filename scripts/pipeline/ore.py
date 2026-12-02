"""LEM-18: residential electricity and gas consumption per commune (Agence ORE).

Run by `job.py` on Databricks (`run.py consumption`). The file is one row per
operator, energy, year, commune and sector, 2011 to 2025. An operator hides a
cell with too few sites: the row has no value and counts the hidden cells.
- silver: every row, typed, its commune resolved in the COG;
- gold: the residential sector per commune and year, operators summed.

Before 2018 the sectors differ and Paris, Lyon and Marseille are given by
arrondissement: the last five years are published, at commune level. A sum
over communes would miss the hidden cells, so no level above is computed.
The self-check is in `tests/test_vacancy_consumption.py`.
"""

SILVER_SQL = """
select
  c.territory_level as level,
  c.territory_code as code,
  cast(r.annee as int) as year,
  case when r.FILIERE = 'Gaz' then 'gas' else 'electricity' end as energy,
  r.OPERATEUR as operator,
  r.CODE_GRAND_SECTEUR as sector,
  r.CODE_CATEGORIE_CONSOMMATION as category,
  r.CODE_SECTEUR_NAF2 as naf2,
  try_cast(r.Nb_sites as decimal(12, 2)) as sites,
  try_cast(r.Conso_totale__MWh_ as decimal(18, 3)) as mwh,
  cast(try_cast(r.nombre_de_mailles_secretisees as double) as int) as withheld_cells,
  r.Code_Commune as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from rows r
left join codes c on c.source_code = r.Code_Commune
"""

# Sites are yearly averages, hence decimals: the sum is rounded, not each row.
# A commune without a row for an energy is not served: every column of that
# energy is null. Served but hidden: no value, and `*_withheld_cells` above 0.
# Residential is the consumption category: one GRDF row has it with an unknown sector.
GOLD_SQL = """
select 'commune' as level, code, year,
  cast(round(sum(case when energy = 'electricity' then sites end)) as int) as electricity_sites,
  sum(case when energy = 'electricity' then mwh end) as electricity_mwh,
  cast(sum(case when energy = 'electricity' then withheld_cells end) as int)
    as electricity_withheld_cells,
  cast(round(sum(case when energy = 'gas' then sites end)) as int) as gas_sites,
  sum(case when energy = 'gas' then mwh end) as gas_mwh,
  cast(sum(case when energy = 'gas' then withheld_cells end) as int) as gas_withheld_cells
from silver
where exclusion is null and level = 'commune' and category = 'RES' and year >= 2021
group by code, year
"""

THEMES = {
    "consumption": {
        "source": "ore",
        # Some operator names span two lines.
        "inputs": {"rows": {"member": "COM_conso_2011_ajd.csv", "multiline": True}},
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
