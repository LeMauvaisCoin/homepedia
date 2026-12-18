"""Every theme the pipeline publishes: its bronze source, its inputs and its queries.

A theme named `x` fills the table `x_indicators` from `gold/x/<run>/gold.parquet`.
`source` is both the entry of `scripts/ingestion/sources.json` and the code of the
row of `public.sources`. Each input is a view of the job: `rows` is the bronze
file, and every theme also gets `codes`, the commune codes of the COG.
"""

from sources import (
    apl,
    arcep,
    ban,
    coastline,
    corine,
    crime,
    dpe,
    drinking_water,
    dvf,
    gaspar,
    georisques,
    insee,
    lovac,
    ore,
    radon,
    rent_map,
    rnic,
    rpls,
    schools,
    sitadel,
)

THEMES: dict[str, dict] = (
    dvf.THEMES
    | insee.THEMES
    | rent_map.THEMES
    | gaspar.THEMES
    | georisques.THEMES
    | dpe.THEMES
    | lovac.THEMES
    | ore.THEMES
    | crime.THEMES
    | schools.THEMES
    | apl.THEMES
    | arcep.THEMES
    | radon.THEMES
    | rnic.THEMES
    | sitadel.THEMES
    | rpls.THEMES
    | drinking_water.THEMES
    | coastline.THEMES
    | corine.THEMES
    | ban.THEMES
)
# Rows per year and exclusion reason; `kept` when the row is counted.
EXCLUSIONS_SQL = """
select year, coalesce(exclusion, 'kept') as reason, count(*) as rows_count
from silver
group by year, coalesce(exclusion, 'kept')
"""
