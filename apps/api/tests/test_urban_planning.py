import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from homepedia_api.db import get_connection
from homepedia_api.main import create_app
from homepedia_api.repositories import urban_planning
from homepedia_api.urban_planning_models import Passage


@pytest.fixture
def app() -> FastAPI:
    """App without databases: the connection is overridden, MongoDB stands as a placeholder."""
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: None
    app.state.collection_mongo = object()
    return app


def test_maps_zoning_plans_to_the_partition_of_their_regulations() -> None:
    assert urban_planning.document_plan("DU_01053") == "DU_01053"
    assert urban_planning.document_plan("200046977_PLUI_20261103") == "DU_200046977"
    assert urban_planning.document_plan("200033579_PLUI_20241212_A") == "DU_200033579_A"


def test_rejects_a_commune_code_that_is_not_one(app: FastAPI) -> None:
    client = TestClient(app)
    for code in ("1053", "01053a", "2C001"):
        response = client.get("/v1/urban-planning/passages", params={"commune": code})
        assert response.status_code == 422


def test_answers_503_without_the_document_store(app: FastAPI) -> None:
    app.state.collection_mongo = None

    response = TestClient(app).get("/v1/urban-planning/coverage")

    assert response.status_code == 503
    assert response.json()["title"] == "Urban planning documents are unavailable"


def test_returns_an_empty_page_for_a_commune_without_regulation(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def no_plan(*_args: object) -> dict[str, set[str]]:
        return {}

    monkeypatch.setattr(urban_planning, "zoned_communes", no_plan)

    response = TestClient(app).get("/v1/urban-planning/passages", params={"commune": "2A004"})

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_passes_the_plans_of_the_commune_and_the_filters(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    async def zoned(*_args: object) -> dict[str, set[str]]:
        return {"DU_01053": {"01053"}}

    async def passages(_mongo: object, plans: list[str], query: object, page: object) -> tuple:
        calls.append((plans, query, page))
        passage = Passage(
            plan="DU_01053",
            version="v1",
            file="01053_reglement.pdf",
            page=3,
            zone="UA",
            theme="hauteur",
            text="La hauteur est limitée à 9 mètres.",
            text_source="text_layer",
            source_url="https://example.test/01053_reglement.pdf#page=3",
        )
        return [passage], 1

    monkeypatch.setattr(urban_planning, "zoned_communes", zoned)
    monkeypatch.setattr(urban_planning, "list_passages", passages)

    response = TestClient(app).get(
        "/v1/urban-planning/passages",
        params={"commune": "01053", "zone": "UA", "theme": "hauteur", "limit": 5},
    )

    assert response.status_code == 200
    assert response.json()["items"][0]["zone"] == "UA"
    ((plans, query, page),) = calls
    assert plans == ["DU_01053"]
    assert (query.zone, query.theme) == ("UA", "hauteur")
    assert (page.limit, page.offset) == (5, 0)


def test_rejects_an_unknown_theme(app: FastAPI) -> None:
    response = TestClient(app).get(
        "/v1/urban-planning/passages", params={"commune": "01053", "theme": "piscine"}
    )

    assert response.status_code == 422


class _Corpus:
    """Stands for the MongoDB collection: records the pipeline, answers the given rows."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.pipelines: list[list[dict]] = []

    async def aggregate(self, pipeline: list[dict]) -> "_Corpus":
        self.pipelines.append(pipeline)
        return self

    async def to_list(self) -> list[dict]:
        return self.rows


async def _zoned(*_args: object) -> dict[str, set[str]]:
    return {"DU_01053": {"01053"}}


def test_counts_the_annexes_apart_from_the_regulations(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    corpus = _Corpus(
        [
            {"_id": "plu", "plans": ["DU_01053"], "files": ["a", "b"], "pages": 350},
            {"_id": "annex", "plans": ["DU_01053"], "files": ["c"], "pages": 52},
        ]
    )
    monkeypatch.setattr(urban_planning, "zoned_communes", _zoned)
    monkeypatch.setattr(urban_planning, "_corpus", lambda _mongo: corpus)

    coverage = TestClient(app).get("/v1/urban-planning/coverage?commune=01053").json()

    assert (coverage["communes"], coverage["regulations"], coverage["annexes"]) == (1, 2, 1)
    assert coverage["pages"] == 350


def test_searches_the_regulations_only(app: FastAPI, monkeypatch: pytest.MonkeyPatch) -> None:
    corpus = _Corpus([{"items": [], "total": []}])
    monkeypatch.setattr(urban_planning, "zoned_communes", _zoned)
    monkeypatch.setattr(urban_planning, "_corpus", lambda _mongo: corpus)

    response = TestClient(app).get("/v1/urban-planning/passages?commune=01053")

    assert response.json()["total"] == 0
    assert corpus.pipelines[0][0]["$match"]["kind"] == "plu"
