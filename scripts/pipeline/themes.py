"""Every theme the pipeline publishes: its bronze source, its inputs and its queries.

A theme named `x` fills the table `x_indicators` from `gold/x/<run>/gold.parquet`.
`source` is both the entry of `scripts/bronze/sources.json` and the code of the
row of `public.sources`. Each input is a view of the job: `rows` is the bronze
file, and every theme also gets `codes`, the commune codes of the COG.
"""

import ban
import crime
import energy
import fibre
import finess
import health
import insee
import land
import lovac
import ore
import radon
import rents
import risks
import rnic
import rpls
import sales
import schools
import sitadel
import water

THEMES: dict[str, dict] = (
    sales.THEMES
    | insee.THEMES
    | rents.THEMES
    | risks.THEMES
    | energy.THEMES
    | lovac.THEMES
    | ore.THEMES
    | crime.THEMES
    | schools.THEMES
    | health.THEMES
    | fibre.THEMES
    | radon.THEMES
    | rnic.THEMES
    | sitadel.THEMES
    | rpls.THEMES
    | water.THEMES
    | land.THEMES
    | ban.THEMES
    | finess.THEMES
)
# Rows per year and exclusion reason; `kept` when the row is counted.
EXCLUSIONS_SQL = """
select year, coalesce(exclusion, 'kept') as reason, count(*) as rows_count
from silver
group by year, coalesce(exclusion, 'kept')
"""
