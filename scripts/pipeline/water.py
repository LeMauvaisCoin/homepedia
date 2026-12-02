"""LEM-18: sanitary control of tap water per commune (ministry of Health).

Run by `job.py` on Databricks (`run.py water`). Two files of the 2025
archive: the samples taken on each distribution network, with their
conclusion against the quality limits (C compliant, N not compliant, D under
derogation, S not measured), and the networks that serve each commune. The
third file, one row per measure, is not read: a measure under the detection
limit is written 0 there.
- silver: one row per commune, network and sample;
- gold: per commune, its networks and their samples of the year.

A sample describes a network, not a commune: a commune gets the samples of
every network that serves it, taken in the commune or not, and a network
counts in each of its communes. No level above the commune is computed. The
self-check is in `tests/test_supply_environment.py`.
"""

# A network is listed once per district of the commune it serves.
SILVER_SQL = """
select distinct
  c.territory_level as level,
  c.territory_code as code,
  2025 as year,
  n.cdreseau as network,
  s.referenceprel as sample,
  s.plvconformitebacterio as bacteriological,
  s.plvconformitechimique as chemical,
  n.inseecommune as source_code,
  case when c.source_code is null then 'out_of_cog' end as exclusion
from networks n
left join samples s on s.cdreseau = n.cdreseau
left join codes c on c.source_code = n.inseecommune
"""

# A network without a sample in the year still counts as a network. The two
# engines do not concatenate a null alike, hence the `case`.
GOLD_SQL = """
with kept as (
  select *, case when sample is not null then concat(network, '|', sample) end as taken
  from silver where exclusion is null
)
select level, code, year,
  cast(count(distinct network) as int) as networks,
  cast(count(distinct taken) as int) as samples,
  cast(count(distinct case when bacteriological = 'N' then taken end) as int)
    as bacteriological_failures,
  cast(count(distinct case when chemical = 'N' then taken end) as int) as chemical_failures,
  cast(count(distinct case when chemical = 'D' then taken end) as int) as chemical_derogations
from kept
group by level, code, year
"""

THEMES = {
    "water": {
        "source": "eau-potable",
        "inputs": {
            "networks": {"file": "dis-2025.zip", "member": "DIS_COM_UDI_2025.txt"},
            "samples": {"file": "dis-2025.zip", "member": "DIS_PLV_2025.txt"},
        },
        "silver": SILVER_SQL,
        "gold": GOLD_SQL,
    }
}
