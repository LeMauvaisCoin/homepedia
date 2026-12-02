from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from homepedia_api.auth import CurrentUserDep
from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import PaginationDep
from homepedia_api.repositories import saved_selections as repository

router = APIRouter(
    prefix="/v1/saved-selections",
    tags=["saved selections"],
    responses={401: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)

CommuneCode = Annotated[str, StringConstraints(pattern=r"^(?:[0-9]{5}|2[AB][0-9]{3})$")]


class ExplorerSelection(BaseModel):
    """The parameters used to restore an explorer view against current publications."""

    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(
        default=None, min_length=1, max_length=80, pattern=r"^[^\x00]+$", examples=["lyon"]
    )
    department: str | None = Field(default=None, pattern=r"^(?:[0-9]{2,3}|2[AB])$", examples=["69"])
    period: int | None = Field(default=None, ge=1900, le=9999, examples=[2024])
    property: Literal["Appartement", "Maison"] = "Appartement"
    sale: Literal["Vente", "VEFA"] = "Vente"
    sort: Literal["name", "code", "population"] = "name"
    order: Literal["asc", "desc"] = "asc"
    page: int = Field(default=1, ge=1, le=100_000)
    selected: CommuneCode | None = Field(default=None, examples=["69123"])
    compare: list[CommuneCode] = Field(
        default_factory=list, max_length=4, examples=[["01053", "69123"]]
    )
    view: Literal["explore", "compare"] = "explore"

    @field_validator("compare")
    @classmethod
    def validate_unique_communes(cls, codes: list[str]) -> list[str]:
        if len(set(codes)) != len(codes):
            raise ValueError("Comparison territories must be distinct")
        return codes


class CreateSavedSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(
        min_length=1, max_length=100, pattern=r"^[^\x00]+$", examples=["Lyon et Bourg-en-Bresse"]
    )
    selection: ExplorerSelection


class SavedSelection(CreateSavedSelection):
    id: UUID
    created_at: datetime


class SavedSelectionPage(BaseModel):
    items: list[SavedSelection]
    total: int
    limit: int
    offset: int


@router.get(
    "",
    operation_id="listSavedSelections",
    summary="List saved selections owned by the signed-in user",
)
async def list_saved_selections(
    response: Response,
    principal: CurrentUserDep,
    connection: ConnectionDep,
    pagination: PaginationDep,
) -> SavedSelectionPage:
    response.headers["Cache-Control"] = "no-store"
    rows, total = await repository.list_saved_selections(connection, principal.subject, pagination)
    return SavedSelectionPage(
        items=[SavedSelection.model_validate(row) for row in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


@router.post(
    "",
    status_code=201,
    operation_id="createSavedSelection",
    summary="Save a search or comparison for the signed-in user",
)
async def create_saved_selection(
    payload: CreateSavedSelection,
    response: Response,
    principal: CurrentUserDep,
    connection: ConnectionDep,
) -> SavedSelection:
    response.headers["Cache-Control"] = "no-store"
    row = await repository.create_saved_selection(
        connection,
        principal.subject,
        payload.name,
        payload.selection.model_dump(mode="json", exclude_none=True),
    )
    return SavedSelection.model_validate(row)


@router.delete(
    "/{selection_id}",
    status_code=204,
    operation_id="deleteSavedSelection",
    summary="Delete a selection owned by the signed-in user",
    responses={404: PROBLEM_RESPONSE},
)
async def delete_saved_selection(
    selection_id: UUID,
    principal: CurrentUserDep,
    connection: ConnectionDep,
) -> Response:
    if not await repository.delete_saved_selection(connection, principal.subject, selection_id):
        raise HTTPException(
            status_code=404,
            detail="Saved selection not found",
            headers={"Cache-Control": "no-store"},
        )
    return Response(status_code=204, headers={"Cache-Control": "no-store"})
