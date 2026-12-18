from datetime import date
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from homepedia_api.pagination import PageParameters
from homepedia_api.theme_models import PublicationInfo

# The themes of scripts/transformation/plu_passages.py, which assigns them.
UrbanTheme = Literal[
    "stationnement",
    "emprise",
    "hauteur",
    "implantation",
    "destination",
    "paysage",
    "aspect",
    "desserte",
    "autre",
]
CommuneCode = Annotated[str, StringConstraints(pattern=r"^(?:\d{5}|2[AB]\d{3})$")]


class PassageQuery(PageParameters):
    """Filter and paginate the passages of the regulations that apply to a commune."""

    commune: CommuneCode = Field(
        description="Commune code. The passages come from every plan zoning part of it.",
        examples=["01053"],
    )
    zone: str | None = Field(
        default=None,
        min_length=1,
        max_length=20,
        description="Zone label of the zoning of the plan, or the zone its sectors belong to "
        "(`UA` for `UA1`), exact match. `general` holds the rules common to all zones.",
        examples=["UA"],
    )
    theme: UrbanTheme | None = Field(default=None, description="Theme of the passage.")
    q: str | None = Field(
        default=None,
        min_length=2,
        max_length=200,
        description="French full-text search. Selects the pages that match, most relevant "
        "first, then their passages that meet the other filters.",
        examples=["piscine"],
    )


class Passage(BaseModel):
    """A run of lines of one page under the same zone and theme, quoted as written."""

    plan: str = Field(description="Géoportail de l'Urbanisme partition.", examples=["DU_01053"])
    version: str = Field(
        description="Géoportail de l'Urbanisme document identifier: changes with each upload.",
        examples=["9870e7bae1193284fea8e27a2b64dbf6"],
    )
    file: str = Field(examples=["01053_reglement_20250623.pdf"])
    page: int = Field(description="Page of the PDF, counted from 1.", examples=[42])
    zone: str = Field(
        description="A zone the zoning of the plan knows, found from the headings of the "
        "regulation. `general` when the passage is outside a zone chapter, or when the "
        "layout of the regulation was not read.",
        examples=["UA"],
    )
    theme: UrbanTheme = Field(
        description="Assigned by keyword rules: 83 % precision and 81 % recall on the "
        "annotated test sample. Fit to search, not to decide."
    )
    text: str
    text_source: Literal["text_layer", "ocr"] = Field(
        description="`ocr` for a scanned page read by Tesseract: check the PDF before quoting."
    )
    source_url: str = Field(description="The PDF on the Géoportail de l'Urbanisme, at the page.")


class PassagePage(BaseModel):
    items: list[Passage]
    total: int
    limit: int
    offset: int


class UrbanPlanningCoverage(BaseModel):
    """What the published regulations cover, for France or for one commune."""

    commune: str | None = Field(description="The commune asked for, or null for France.")
    communes: int = Field(description="Communes zoned by a plan whose regulation is published.")
    plans: int
    regulations: int = Field(description="Written regulations of the plans, as PDF files.")
    annexes: int = Field(
        description="Other regulations filed with the plans (risk prevention, heritage, "
        "advertising, water...): kept, not split into passages, left out of the page counts."
    )
    pages: int
    scanned_pages: int = Field(description="Pages without a text layer.")
    ocr_pages: int = Field(description="Scanned pages read by OCR.")
    split_pages: int = Field(description="Pages split into passages.")
    passage_methods: list[str] = Field(description="Versions of the splitting rules in use.")


UrbanZoneType = Literal["U", "AUc", "AUs", "A", "Ah", "N", "Nh"]
PolygonCoordinates = list[list[list[float]]]
MultiPolygonCoordinates = list[list[list[list[float]]]]

MAX_GEOMETRY_LIMIT = 25
MAX_UNSIMPLIFIED_GEOMETRY_LIMIT = 10


class GeoJsonGeometry(BaseModel):
    """WGS 84 GeoJSON polygonal geometry."""

    type: Literal["Polygon", "MultiPolygon"]
    coordinates: PolygonCoordinates | MultiPolygonCoordinates


class UrbanZoneQuery(PageParameters):
    """Filter and paginate published PostGIS zoning polygons for a commune."""

    commune: CommuneCode = Field(
        description="Official commune code whose published zoning polygons are queried.",
        examples=["01053"],
    )
    zone_type: UrbanZoneType | None = Field(
        default=None,
        description="CNIG zoning category (`U`, `AUc`, `AUs`, `A`, `Ah`, `N`, `Nh`).",
    )
    label: str | None = Field(
        default=None,
        min_length=1,
        max_length=40,
        description="Exact zone label in the plan (for example `UA` or `UA1`).",
        examples=["UA"],
    )
    include_geometry: bool = Field(
        default=False,
        description="Include WGS 84 GeoJSON geometry for each returned zone. Limits page size "
        "to at most 25 zones (or 10 when `simplify_tolerance` is 0).",
    )
    simplify_tolerance: float = Field(
        default=0.0001,
        ge=0.0,
        le=0.01,
        description="PostGIS ST_SimplifyPreserveTopology tolerance in degrees (WGS 84) applied "
        "when `include_geometry` is true. Set to `0` to disable simplification (max 10 zones).",
    )

    @model_validator(mode="after")
    def validate_geometry_payload_bounds(self) -> Self:
        if self.include_geometry:
            if self.simplify_tolerance == 0 and self.limit > MAX_UNSIMPLIFIED_GEOMETRY_LIMIT:
                raise ValueError(
                    "When include_geometry is true and simplify_tolerance is 0, "
                    f"limit must be at most {MAX_UNSIMPLIFIED_GEOMETRY_LIMIT}."
                )
            if self.limit > MAX_GEOMETRY_LIMIT:
                raise ValueError(
                    f"When include_geometry is true, limit must be at most {MAX_GEOMETRY_LIMIT}."
                )
        return self


class UrbanZone(BaseModel):
    """Published local urban plan zoning polygon from PostGIS."""

    gid: int = Field(description="Polygon identifier within the zoning publication.", examples=[1])
    plan: str = Field(
        description="Plan identifier as published in the zoning layer.",
        examples=["200046977_PLUI_20261103"],
    )
    document_plan: str = Field(
        description="Géoportail de l'Urbanisme partition matching `/v1/urban-planning/passages`.",
        examples=["DU_200046977"],
    )
    commune_code: str = Field(
        description="Official commune code containing the polygon.", examples=["01053"]
    )
    label: str = Field(description="Zone label in the plan.", examples=["UA"])
    description: str | None = Field(description="Optional description from the zoning layer.")
    zone_type: UrbanZoneType = Field(description="CNIG zoning category.")
    validated_on: date | None = Field(description="Validation date of the plan, if provided.")
    area_ha: float = Field(
        description="Polygon area in hectares computed on the WGS 84 spheroid.",
        examples=[12.45],
    )
    geometry: GeoJsonGeometry | None = Field(
        default=None,
        description="WGS 84 GeoJSON geometry, present only when `include_geometry` is true.",
    )


class UrbanZoneSummary(BaseModel):
    """Aggregated summary of a zone label and type within a commune."""

    label: str = Field(description="Zone label in the plan.", examples=["UA"])
    zone_type: UrbanZoneType = Field(description="CNIG zoning category.")
    zones_count: int = Field(description="Number of polygons for this label and category.")
    total_area_ha: float = Field(description="Combined spheroidal area in hectares.")


class UrbanZonePage(BaseModel):
    """Paginated zoning polygons and full label/type summary for a commune."""

    commune: str = Field(description="Requested commune code.", examples=["01053"])
    items: list[UrbanZone]
    summary: list[UrbanZoneSummary] = Field(
        description="Distinct zone labels and types in the commune, independent of pagination."
    )
    total: int = Field(description="Total number of zones matching the filters.")
    limit: int
    offset: int
    publication: PublicationInfo | None = Field(
        description="Active zoning publication metadata, or null when unpublished."
    )
