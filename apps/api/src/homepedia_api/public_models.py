from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

TerritoryLevel = Literal["national", "region", "departement", "commune", "arrondissement"]
TerritorySort = Literal["name", "code", "population"]
IndicatorSort = Literal["year", "code", "sales_count", "median_price_m2"]
SortOrder = Literal["asc", "desc"]
DwellingType = Literal["Maison", "Appartement"]
SaleType = Literal["Vente", "VEFA"]
TerritoryCode = Annotated[
    str, StringConstraints(min_length=1, max_length=16, pattern=r"^[a-zA-Z0-9]+$")
]
ObservationYear = Annotated[int, Field(ge=1900, le=9999)]


class TerritoryFilters(BaseModel):
    level: TerritoryLevel | None = Field(None, description="Territorial level.", frozen=True)
    q: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
        description="Case-insensitive match on the name or prefix of the code.",
        examples=["lyon"],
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


class Catalogue(BaseModel):
    indicators: list[IndicatorDefinition]
    sales_publication: SalesPublication | None
    method: str
    limits: str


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
