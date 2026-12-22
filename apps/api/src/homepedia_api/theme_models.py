from typing import Literal

from pydantic import BaseModel, Field, field_validator

from homepedia_api.pagination import MAX_EXPLORER_PAGE_SIZE
from homepedia_api.public_models import (
    DwellingType,
    ExplorerLevel,
    IndicatorDefinition,
    ObservationYear,
    PublicationInfo,
    SaleType,
    SortOrder,
    Territory,
    TerritoryCode,
    TerritoryLevel,
    ThemeCategory,
    ThemeCode,
    ThemePublication,
    ThemeSummary,
)

__all__ = [
    "IndicatorValue",
    "PublicationInfo",
    "RentSegment",
    "TerritoryProfile",
    "TerritoryProfileQuery",
    "TerritoryThemeEntry",
    "ThemeCategory",
    "ThemeCode",
    "ThemeComparison",
    "ThemeComparisonRow",
    "ThemeComparisonSelection",
    "ThemeIndicatorFilters",
    "ThemeIndicatorPage",
    "ThemeList",
    "ThemeObservation",
    "ThemePublication",
    "ThemeSummary",
]

RentSegment = Literal["flat", "flat_1_2_rooms", "flat_3_rooms_plus", "house"]
IndicatorValue = int | float | bool | str | None


class ThemeList(BaseModel):
    """Catalogue of all published indicator themes."""

    items: list[ThemeSummary]


class ThemeObservation(BaseModel):
    """Single published indicator observation for a territory, year and dimension slice."""

    code: str = Field(
        description="Official geographic code, kept as a string (leading zeros).",
        examples=["01053"],
    )
    level: TerritoryLevel = Field(description="Geographic level of the observation.")
    year: int = Field(description="Reference year of the observation.", examples=[2025])
    dimensions: dict[str, str] = Field(
        default_factory=dict,
        description="Extra breakdown dimensions (empty for non-dimensional themes).",
        examples=[{"segment": "flat"}],
    )
    values: dict[str, IndicatorValue] = Field(
        description="Indicator values keyed by indicator code. Null means withheld or absent, "
        "never substituted with zero.",
        examples=[{"median_living_standard": 22500.0, "poverty_rate": 14.2}],
    )


class ThemeIndicatorFilters(BaseModel):
    """Filter and sort parameters for observations within a single theme."""

    level: TerritoryLevel | None = Field(default=None, description="Geographic level filter.")
    code: TerritoryCode | None = Field(
        default=None, description="Single territory code filter.", examples=["01053"]
    )
    codes: list[TerritoryCode] = Field(
        default_factory=list,
        max_length=MAX_EXPLORER_PAGE_SIZE,
        description="Repeat to filter by exact territory codes at the requested level.",
        examples=[["01053", "69123"]],
    )
    year: ObservationYear | None = Field(
        default=None, description="Reference year filter.", examples=[2025]
    )
    dwelling_type: DwellingType | None = Field(
        default=None,
        description="Dwelling type breakdown (supported by `sales` and `energy`).",
    )
    sale_type: SaleType | None = Field(
        default=None,
        description="Sale type breakdown (supported by `sales`).",
    )
    segment: RentSegment | None = Field(
        default=None,
        description="Rent market segment breakdown (supported by `rents`).",
    )
    sort: str = Field(
        default="year",
        min_length=1,
        max_length=64,
        description="Sort field: `year`, `code`, or an indicator code of the requested theme.",
        examples=["year"],
    )
    order: SortOrder = Field(default="desc", description="Sort direction (`asc` or `desc`).")


class ThemeIndicatorPage(BaseModel):
    """Paginated observations of one indicator theme with provenance and definitions."""

    theme: ThemeCode
    items: list[ThemeObservation]
    total: int = Field(description="Total number of observations matching the filters.")
    limit: int
    offset: int
    publication: ThemePublication | None
    indicators: list[IndicatorDefinition]
    method: str
    limits: str


class ThemeComparisonSelection(BaseModel):
    """Selection and shared criteria for comparing territories on a theme."""

    level: ExplorerLevel = Field(
        default="commune", description="Geographic level shared by all territories."
    )

    codes: list[TerritoryCode] = Field(
        min_length=2,
        max_length=4,
        description="Two to four distinct territory codes to compare in the requested order.",
        examples=[["01053", "69123"]],
    )
    year: ObservationYear | None = Field(
        default=None,
        description="Year shared by all territories. Defaults to the latest published year.",
    )
    dwelling_type: DwellingType | None = Field(
        default=None,
        description="Dwelling type breakdown for `sales` and `energy` (defaults to `Appartement`).",
    )
    sale_type: SaleType | None = Field(
        default=None,
        description="Sale type breakdown for `sales` (defaults to `Vente`).",
    )
    segment: RentSegment | None = Field(
        default=None,
        description="Rent segment breakdown for `rents` (defaults to `flat`).",
    )

    @field_validator("codes")
    @classmethod
    def validate_unique_codes(cls, codes: list[str]) -> list[str]:
        if len(set(codes)) != len(codes):
            raise ValueError("Territory codes must be distinct.")
        return codes


class ThemeComparisonRow(BaseModel):
    """Comparison entry for one territory in the requested order."""

    territory: Territory
    observation: ThemeObservation | None
    status: Literal["available", "low_count", "missing"] = Field(
        description="`available` when published, `low_count` when sample-size thresholds hide "
        "summary statistics, or `missing` when no observation exists for the shared criteria."
    )


class ThemeComparison(BaseModel):
    """Side-by-side comparison of two to four territories on a single indicator theme."""

    theme: ThemeCode
    items: list[ThemeComparisonRow]
    year: int | None
    dimensions: dict[str, str] = Field(
        default_factory=dict,
        description="Effective dimension slice shared by every row in the comparison.",
    )
    publication: ThemePublication | None
    indicators: list[IndicatorDefinition]
    method: str
    limits: str


class TerritoryProfileQuery(BaseModel):
    """Filters for a territory profile across themes."""

    themes: list[ThemeCode] | None = Field(
        default=None,
        max_length=29,
        description="Optional subset of themes to include. Defaults to all themes.",
        examples=[["income", "risks"]],
    )
    year: ObservationYear | None = Field(
        default=None,
        description="Optional year applied to every requested theme. When omitted, each theme "
        "returns its latest available observation per dimension slice.",
    )

    @field_validator("themes")
    @classmethod
    def validate_unique_themes(cls, themes: list[ThemeCode] | None) -> list[ThemeCode] | None:
        if themes is not None and len(set(themes)) != len(themes):
            raise ValueError("Theme codes must be distinct.")
        return themes


class TerritoryThemeEntry(BaseModel):
    """Latest (or requested-year) observations for one theme on a territory profile."""

    theme: ThemeCode
    label: str
    category: ThemeCategory
    status: Literal["available", "missing", "unpublished"] = Field(
        description="`available` when at least one observation exists, `missing` when the theme "
        "is published but has no row for this territory or year, `unpublished` when no active "
        "publication exists."
    )
    year: int | None = Field(
        description="Most recent year among the returned observations, or null if unavailable."
    )
    observations: list[ThemeObservation] = Field(
        description="One observation per dimension slice. "
        "Years may differ when no year was requested."
    )
    publication: ThemePublication | None
    indicators: list[IndicatorDefinition]
    method: str
    limits: str


class TerritoryProfile(BaseModel):
    """Multi-theme profile aggregating published indicators for a single territory."""

    territory: Territory
    year: int | None = Field(
        description="Requested year filter, or null when each theme uses its latest year."
    )
    themes: list[TerritoryThemeEntry]
