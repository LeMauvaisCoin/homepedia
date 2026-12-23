from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from homepedia_api.pagination import MAX_EXPLORER_PAGE_SIZE

ExplorerLevel = Literal["region", "departement", "commune", "arrondissement"]
TerritoryLevel = Literal["national", ExplorerLevel]
TerritorySort = Literal["name", "code", "population"]
IndicatorSort = Literal["year", "code", "sales_count", "median_price_m2"]
SortOrder = Literal["asc", "desc"]
DwellingType = Literal["Maison", "Appartement"]
SaleType = Literal["Vente", "VEFA"]
TerritoryCode = Annotated[
    str, StringConstraints(min_length=1, max_length=16, pattern=r"^[a-zA-Z0-9]+$")
]
ObservationYear = Annotated[int, Field(ge=1900, le=9999)]

ThemeCode = Literal[
    "sales",
    "rents",
    "income",
    "population",
    "employment",
    "housing",
    "energy",
    "vacancy",
    "condominiums",
    "construction",
    "social_housing",
    "businesses",
    "business_creations",
    "facilities",
    "primary_schools",
    "middle_schools",
    "high_schools",
    "medical_access",
    "fibre",
    "crime",
    "risks",
    "clay_risk",
    "seismic_tri",
    "radon",
    "water",
    "coastline",
    "consumption",
    "land_cover",
    "addresses",
]

ThemeCategory = Literal[
    "market",
    "demographics",
    "housing",
    "economy",
    "services",
    "environment_risks",
    "territory",
]


class TerritoryFilters(BaseModel):
    level: TerritoryLevel | None = Field(None, description="Territorial level.", frozen=True)
    q: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
        description="Case-insensitive match on the name or prefix of the code.",
        examples=["lyon"],
    )
    codes: list[TerritoryCode] = Field(
        default_factory=list,
        max_length=MAX_EXPLORER_PAGE_SIZE,
        description="Repeat to filter by exact territory codes at the requested level.",
    )
    department_code: TerritoryCode | None = None
    region_code: TerritoryCode | None = None
    sort: TerritorySort = "name"
    order: SortOrder = "asc"


class IndicatorFilters(BaseModel):
    level: TerritoryLevel | None = None
    code: TerritoryCode | None = None
    codes: list[TerritoryCode] = Field(default_factory=list, max_length=100)
    year: ObservationYear | None = None
    dwelling_type: DwellingType | None = None
    sale_type: SaleType | None = None
    sort: IndicatorSort = "year"
    order: SortOrder = "desc"


class ComparisonSelection(BaseModel):
    codes: list[TerritoryCode] = Field(min_length=2, max_length=4, examples=[["01053", "69123"]])
    year: ObservationYear | None = Field(
        default=None,
        description="Year shared by all communes. Defaults to the latest published year.",
    )
    dwelling_type: DwellingType = "Appartement"
    sale_type: SaleType = "Vente"

    @field_validator("codes")
    @classmethod
    def validate_unique_codes(cls, codes: list[str]) -> list[str]:
        if len(set(codes)) != len(codes):
            raise ValueError("Commune codes must be distinct.")
        return codes


class Territory(BaseModel):
    code: str = Field(
        description="Official geographic code, kept as a string (leading zeros).",
        examples=["01053"],
    )
    level: TerritoryLevel
    name: str = Field(examples=["Bourg-en-Bresse"])
    department_code: str | None = Field(examples=["01"])
    region_code: str | None = Field(examples=["84"])
    population: int | None = Field(description="Municipal population.", examples=[42372])
    longitude: float = Field(examples=[5.2469])
    latitude: float = Field(examples=[46.2027])
    geography_version: str = Field(examples=["cog-2025"])


class TerritoryPage(BaseModel):
    items: list[Territory]
    total: int = Field(description="Number of territories matching the filters.")
    limit: int
    offset: int


class Source(BaseModel):
    code: str
    name: str
    publisher: str
    license: str
    homepage_url: str


class DatasetVersion(BaseModel):
    source_code: str
    version: str
    collected_at: datetime


class PublicationInfo(BaseModel):
    """Provenance metadata for an active publication."""

    id: str = Field(description="Published release identifier.", examples=["42"])
    geography_version: str = Field(
        description="Official geographic code vintage.", examples=["cog-2025"]
    )
    published_at: datetime = Field(description="UTC timestamp when the publication went live.")
    datasets: list[DatasetVersion] = Field(
        description="Bronze dataset versions used to compute this publication."
    )


class ThemePublication(PublicationInfo):
    """Active publication for an indicator theme, including covered years."""

    years: list[int] = Field(
        description="Years with observations in this publication, newest first.",
        examples=[[2025, 2024]],
    )


class SalesPublication(BaseModel):
    id: str
    geography_version: str
    published_at: datetime
    years: list[int] = Field(description="Years with sales observations, newest first.")
    datasets: list[DatasetVersion]


class IndicatorDefinition(BaseModel):
    theme: str
    code: str
    label: str
    unit: str
    definition: str
    source: Source


class ThemeSummary(BaseModel):
    """Metadata, coverage and active publication for one indicator theme."""

    theme: ThemeCode = Field(description="Stable theme identifier.", examples=["income"])
    label: str = Field(
        description="Display label for the theme.", examples=["Revenus et pauvreté (Filosofi)"]
    )
    category: ThemeCategory = Field(
        description="Functional category grouping related themes.", examples=["demographics"]
    )
    levels: list[TerritoryLevel] = Field(
        description="Geographic levels published for this theme.",
        examples=[["region", "departement", "commune", "arrondissement"]],
    )
    dimensions: list[str] = Field(
        description="Extra breakdown dimensions beyond territory and year.",
        examples=[["dwelling_type", "sale_type"]],
    )
    publication: ThemePublication | None = Field(
        description="Current active publication in the active geography vintage, or null."
    )
    indicators: list[IndicatorDefinition] = Field(
        description="Indicator definitions, units and sources belonging to this theme."
    )
    method: str = Field(description="Methodology note for this theme.")
    limits: str = Field(description="Known coverage limits and interpretation caveats.")


class CatalogueTheme(BaseModel):
    """Compact theme summary in `/v1/catalogue` referencing definitions in `indicators`."""

    theme: ThemeCode = Field(description="Stable theme identifier.", examples=["income"])
    label: str = Field(
        description="Display label for the theme.", examples=["Revenus et pauvreté (Filosofi)"]
    )
    category: ThemeCategory = Field(
        description="Functional category grouping related themes.", examples=["demographics"]
    )
    levels: list[TerritoryLevel] = Field(
        description="Geographic levels published for this theme.",
        examples=[["region", "departement", "commune", "arrondissement"]],
    )
    dimensions: list[str] = Field(
        description="Extra breakdown dimensions beyond territory and year.",
        examples=[["dwelling_type", "sale_type"]],
    )
    publication: ThemePublication | None = Field(
        description="Current active publication in the active geography vintage, or null."
    )
    indicator_codes: list[str] = Field(
        description="Codes of the indicators belonging to this theme (detailed in `indicators`).",
        examples=[["median_living_standard", "poverty_rate"]],
    )
    method: str = Field(description="Methodology note for this theme.")
    limits: str = Field(description="Known coverage limits and interpretation caveats.")


class Catalogue(BaseModel):
    indicators: list[IndicatorDefinition]
    sales_publication: SalesPublication | None
    method: str
    limits: str
    themes: list[CatalogueTheme] = Field(
        default_factory=list,
        description="All published indicator themes, their active publications, metadata and "
        "indicator codes (full definitions are in `indicators`).",
    )


class SalesObservation(BaseModel):
    code: str
    level: TerritoryLevel
    year: int
    dwelling_type: DwellingType
    sale_type: SaleType
    sales_count: int
    median_price_m2: float | None
    q25_price_m2: float | None
    q75_price_m2: float | None
    median_price: float | None
    median_surface: float | None


class IndicatorPage(BaseModel):
    items: list[SalesObservation]
    total: int
    limit: int
    offset: int
    publication: SalesPublication | None
    indicators: list[IndicatorDefinition]
    method: str
    limits: str


class ComparisonRow(BaseModel):
    territory: Territory
    observation: SalesObservation | None
    status: Literal["available", "low_count", "missing"]


class Comparison(BaseModel):
    items: list[ComparisonRow]
    year: int | None
    dwelling_type: DwellingType
    sale_type: SaleType
    publication: SalesPublication | None
    indicators: list[IndicatorDefinition]
    method: str
    limits: str
