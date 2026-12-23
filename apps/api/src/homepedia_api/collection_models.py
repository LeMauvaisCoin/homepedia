from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from homepedia_api.pagination import PageParameters


class CollectionQuery(PageParameters):
    q: str = Field(default="", max_length=100)
    order: Literal["asc", "desc"] = "desc"


class RunQuery(CollectionQuery):
    sort: Literal["id", "requested_at", "status", "completed_files"] = "id"


class ManifestQuery(CollectionQuery):
    source: str | None = Field(default=None, max_length=64)
    run: str | None = Field(default=None, max_length=64)
    sort: Literal["title", "status", "run_at"] = "run_at"


class RejectionQuery(CollectionQuery):
    dataset: str | None = Field(default=None, max_length=64)
    sort: Literal["dataset", "year", "reason", "mutations", "run"] | None = None


class CollectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=64, examples=["dvf"])
    retry_of: int | None = Field(default=None, gt=0)


class QueuedCollection(BaseModel):
    id: int


class CollectionSource(BaseModel):
    code: str
    title: str


class CollectionRun(BaseModel):
    id: int
    source: str
    snapshot_day: date
    requested_by: str
    requested_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    retry_of: int | None
    retried: bool
    status: Literal["todo", "doing", "stalled", "failed", "succeeded", "cancelled", "aborted"]
    completed_files: int
    total_files: int | None
    manifest_run: str | None
    failure: str | None


class CollectionWorkerStatus(BaseModel):
    available: bool
    last_heartbeat: datetime | None


class CollectionUpdate(BaseModel):
    worker: CollectionWorkerStatus
    runs: list[CollectionRun]


class ManifestEntry(BaseModel):
    run: str
    run_at: datetime
    source: str
    title: str
    source_url: str | None = None
    last_modified: str | None = None
    key: str
    status: str
    size: int | None = None
    sha256: str | None = None
    error: str | None = None


class RejectionSummary(BaseModel):
    run: str
    dataset: str
    version: str | None = None
    year: int | None = None
    reason: str
    mutations: int | None = None


class CollectionPublicationDataset(BaseModel):
    source_code: str
    version: str


class CollectionPublication(BaseModel):
    id: int
    scope: str
    geography_version: str
    published_at: datetime
    datasets: list[CollectionPublicationDataset]


class ManifestPage(BaseModel):
    items: list[ManifestEntry]
    total: int
    limit: int
    offset: int


class RejectionPage(BaseModel):
    items: list[RejectionSummary]
    total: int
    limit: int
    offset: int
