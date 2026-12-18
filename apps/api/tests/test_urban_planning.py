from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.db import create_database_engine, get_connection
from homepedia_api.main import create_app
from homepedia_api.repositories import urban_planning
from homepedia_api.settings import get_settings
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


def test_zones_rejects_invalid_query_parameters(offline_client: TestClient) -> None:
    assert (
        offline_client.get("/v1/urban-planning/zones", params={"commune": "1053"}).status_code
        == 422
    )
    assert (
        offline_client.get(
            "/v1/urban-planning/zones", params={"commune": "01053", "zone_type": "INVALID"}
        ).status_code
        == 422
    )
    assert (
        offline_client.get(
            "/v1/urban-planning/zones", params={"commune": "01053", "simplify_tolerance": 0.5}
        ).status_code
        == 422
    )
    assert (
        offline_client.get(
            "/v1/urban-planning/zones",
            params={"commune": "01053", "include_geometry": True, "limit": 26},
        ).status_code
        == 422
    )
    assert (
        offline_client.get(
            "/v1/urban-planning/zones",
            params={
                "commune": "01053",
                "include_geometry": True,
                "simplify_tolerance": 0,
                "limit": 11,
            },
        ).status_code
        == 422
    )


@pytest.fixture
def published_zones_client() -> Iterator[TestClient]:
    app = create_app()

    async def get_test_connection() -> AsyncIterator[AsyncConnection]:
        engine = create_database_engine(get_settings().sqlalchemy_url)
        try:
            async with engine.connect() as connection:
                await connection.execute(
                    text("""
                    with pub as (
                        insert into public.publications
                            (scope, geography_version, status, published_at)
                        values ('zoning', 'cog-2025', 'published', now())
                        returning id
                    ),
                    dataset as (
                        insert into public.datasets
                            (source_code, version, collected_at, bronze_prefix)
                        values ('gpu-zonage', 'fixture-zoning-2026', now(), 'test/zoning')
                        returning id
                    ),
                    linked as (
                        insert into public.publication_datasets (publication_id, dataset_id)
                        select pub.id, dataset.id from pub cross join dataset
                    )
                    insert into public.urban_zones
                        (publication_id, gid, plan, geography_version, level, commune_code,
                         label, description, zone_type, validated_on, geometry)
                    select pub.id, gid, plan, 'cog-2025', 'commune', commune_code,
                           label, description, zone_type, validated_on,
                           extensions.st_geomfromtext(wkt, 4326)
                    from pub
                    cross join (
                        values
                            (
                                1, '200046977_PLUI_20261103', '01053', 'UA', 'Centre urbain', 'U',
                                date '2025-06-23',
                                'MULTIPOLYGON(((5.24 46.20, 5.25 46.20, 5.25 46.21, '
                                || '5.24 46.21, 5.24 46.20)))'
                            ),
                            (
                                2, '200046977_PLUI_20261103', '01053', 'UA',
                                'Centre urbain nord', 'U', date '2025-06-23',
                                'MULTIPOLYGON(((5.25 46.20, 5.26 46.20, 5.26 46.21, '
                                || '5.25 46.21, 5.25 46.20)))'
                            ),
                            (
                                3, '200046977_PLUI_20261103', '01053', 'N', 'Zone naturelle', 'N',
                                date '2025-06-23',
                                'MULTIPOLYGON(((5.26 46.20, 5.28 46.20, 5.28 46.22, '
                                || '5.26 46.22, 5.26 46.20)))'
                            ),
                            (
                                4, 'DU_69123', '69123', 'UB', 'Quartier mixte', 'U',
                                date '2025-01-10',
                                'MULTIPOLYGON(((4.83 45.75, 4.84 45.75, 4.84 45.76, '
                                || '4.83 45.76, 4.83 45.75)))'
                            )
                    ) as v(gid, plan, commune_code, label, description,
                           zone_type, validated_on, wkt)
                """)
                )
                yield connection
        finally:
            await engine.dispose()

    app.dependency_overrides[get_connection] = get_test_connection
    with TestClient(app) as client:
        yield client


@pytest.mark.integration
def test_zones_returns_empty_page_when_unpublished(database_client: TestClient) -> None:
    response = database_client.get("/v1/urban-planning/zones", params={"commune": "01053"})

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "commune": "01053",
        "items": [],
        "summary": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
        "publication": None,
    }


@pytest.mark.integration
def test_zones_lists_summary_filters_and_optional_geojson_without_mongodb(
    published_zones_client: TestClient,
) -> None:
    # Works even without MongoDB configured.
    response = published_zones_client.get(
        "/v1/urban-planning/zones",
        params={"commune": "01053", "zone_type": "U", "limit": 1, "offset": 0},
    )

    assert response.status_code == 200
    page = response.json()
    assert page["commune"] == "01053"
    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert page["items"][0]["label"] == "UA"
    assert page["items"][0]["document_plan"] == "DU_200046977"
    assert page["items"][0]["area_ha"] > 50
    assert page["items"][0]["geometry"] is None
    assert page["publication"]["datasets"][0]["version"] == "fixture-zoning-2026"
    # Summary covers all zones in the commune regardless of pagination and zone_type filter.
    assert [
        (entry["zone_type"], entry["label"], entry["zones_count"]) for entry in page["summary"]
    ] == [
        ("N", "N", 1),
        ("U", "UA", 2),
    ]

    with_geom = published_zones_client.get(
        "/v1/urban-planning/zones",
        params={
            "commune": "01053",
            "label": "N",
            "include_geometry": True,
            "simplify_tolerance": 0.0001,
        },
    )
    assert with_geom.status_code == 200
    geom_page = with_geom.json()
    assert geom_page["total"] == 1
    geometry = geom_page["items"][0]["geometry"]
    assert geometry is not None
    assert geometry["type"] in ("Polygon", "MultiPolygon")
    assert geometry["coordinates"]

    unsimplified = published_zones_client.get(
        "/v1/urban-planning/zones",
        params={
            "commune": "69123",
            "include_geometry": True,
            "simplify_tolerance": 0,
            "limit": 10,
        },
    )
    assert unsimplified.status_code == 200
    assert unsimplified.json()["items"][0]["geometry"]["type"] == "MultiPolygon"
