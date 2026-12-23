from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, Field


@dataclass(frozen=True, slots=True)
class Pagination:
    limit: Annotated[int, Query(ge=1, le=100)] = 20
    offset: Annotated[int, Query(ge=0)] = 0


PaginationDep = Annotated[Pagination, Depends()]


MAX_EXPLORER_PAGE_SIZE = 120


class PageParameters(BaseModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)

    @property
    def pagination(self) -> Pagination:
        return Pagination(limit=self.limit, offset=self.offset)


class ExplorerPageParameters(PageParameters):
    limit: int = Field(default=20, ge=1, le=MAX_EXPLORER_PAGE_SIZE)
