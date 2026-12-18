from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from homepedia_api.pagination import PageParameters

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
