import csv
from collections.abc import Iterable
from io import StringIO
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.pagination import Pagination
from homepedia_api.public_models import (
    ComparisonSelection,
    DwellingType,
    ObservationYear,
    SalesObservation,
    SalesPublication,
    SaleType,
    Territory,
    TerritoryFilters,
)
from homepedia_api.services import public

MAX_TERRITORIES = 5000
EXPORT_TIMEOUT_SECONDS = 10

_COLUMNS = (
    "code_insee",
    "commune",
    "departement",
    "region",
    "population_habitants",
    "annee",
    "type_logement",
    "type_vente",
    "ventes_nombre",
    "prix_median_eur_m2",
    "prix_q25_eur_m2",
    "prix_q75_eur_m2",
    "prix_median_eur",
    "surface_mediane_m2",
    "millesime_geographique",
    "publication",
    "date_publication",
    "sources_versions",
    "filtres_json",
    "methode",
    "limites",
)


class TooManyTerritoriesError(ValueError):
    """The full selection exceeds the synchronous export limit."""


class ExportFilters(TerritoryFilters):
    level: Literal["commune"] = Field("commune", frozen=True)
    year: ObservationYear | None = None
    dwelling_type: DwellingType = "Appartement"
    sale_type: SaleType = "Vente"


def _csv_text(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\r", "\t", "\n")):
        return "'" + value
    return value


def _render(
    rows: Iterable[tuple[Territory, SalesObservation | None]],
    filters: BaseModel,
    year: int | None,
    dwelling_type: DwellingType,
    sale_type: SaleType,
    publication: SalesPublication | None,
    method: str,
    limits: str,
) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(_COLUMNS)
    metadata = (
        publication.id if publication else None,
        publication.published_at.isoformat() if publication else None,
        "; ".join(f"{d.source_code}:{d.version}" for d in publication.datasets)
        if publication
        else None,
        filters.model_dump_json(exclude_none=True),
        method,
        limits,
    )
    for territory, observation in rows:
        cells = (
            territory.code,
            territory.name,
            territory.department_code,
            territory.region_code,
            territory.population,
            year,
            dwelling_type,
            sale_type,
            observation.sales_count if observation else None,
            observation.median_price_m2 if observation else None,
            observation.q25_price_m2 if observation else None,
            observation.q75_price_m2 if observation else None,
            observation.median_price if observation else None,
            observation.median_surface if observation else None,
            territory.geography_version,
            *metadata,
        )
        writer.writerow(_csv_text(value) if isinstance(value, str) else value for value in cells)
    return output.getvalue()


async def export_comparison(connection: AsyncConnection, selection: ComparisonSelection) -> str:
    comparison = await public.compare_communes(connection, selection)
    return _render(
        ((row.territory, row.observation) for row in comparison.items),
        selection,
        comparison.year,
        comparison.dwelling_type,
        comparison.sale_type,
        comparison.publication,
        comparison.method,
        comparison.limits,
    )


async def export_search(connection: AsyncConnection, filters: ExportFilters) -> str:
    page = await public.list_territories(connection, filters, Pagination(limit=MAX_TERRITORIES + 1))
    if page.total > MAX_TERRITORIES:
        raise TooManyTerritoriesError(
            f"Filter to at most {MAX_TERRITORIES} communes before exporting."
        )
    catalogue = await public.get_catalogue(connection, theme="sales")
    publication = catalogue.sales_publication
    year = filters.year
    if year is None and publication and publication.years:
        year = publication.years[0]
    observations = await public.sales_for_communes(
        connection,
        publication,
        [t.code for t in page.items],
        year,
        filters.dwelling_type,
        filters.sale_type,
    )
    return _render(
        ((t, observations.get(t.code)) for t in page.items),
        filters,
        year,
        filters.dwelling_type,
        filters.sale_type,
        publication,
        catalogue.method,
        catalogue.limits,
    )
