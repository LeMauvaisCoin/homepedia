from collections.abc import AsyncIterator, Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.db import create_database_engine, get_connection
from homepedia_api.main import create_app
from homepedia_api.settings import get_settings


def test_rejects_duplicate_commune_codes(offline_client: TestClient) -> None:
    response = offline_client.get("/v1/comparison", params={"codes": ["01053", "01053"]})

    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["errors"][0]["location"] == "query.codes"


def test_rejects_unknown_sort_field(offline_client: TestClient) -> None:
    response = offline_client.get("/v1/indicators", params={"sort": "publication_id"})

    assert response.status_code == 422
    assert response.json()["errors"][0]["location"] == "query.sort"


@pytest.fixture
def published_data_client() -> Iterator[TestClient]:
    app = create_app()

    async def get_test_connection() -> AsyncIterator[AsyncConnection]:
        engine = create_database_engine(get_settings().sqlalchemy_url)
        try:
            async with engine.connect() as connection:
                await connection.execute(
                    text("""
                    with releases as (
                        insert into public.publications
                            (scope, geography_version, status, published_at)
                        values
                            ('sales', 'cog-2025', 'published', now()),
                            ('sales', 'cog-2025', 'withdrawn', now()),
                            ('sales', 'cog-2025', 'draft', null)
                        returning id, status
                    ),
                    fixture_sales (code, year, sales_count, median_price_m2, q25_price_m2,
                                   q75_price_m2) as (
                        values
                            ('01053', 2025, 2, null, null, null),
                            ('69123', 2025, 26, 5000, 4000, 6000),
                            ('74010', 2025, 14, 6000, null, null),
                            ('38185', 2024, 17, 3500, 3000, 4000)
                    )
                    insert into public.sales_indicators
                        (publication_id, geography_version, level, code, year,
                         dwelling_type, sale_type, sales_count, median_price_m2,
                         q25_price_m2, q75_price_m2)
                    select releases.id, 'cog-2025', 'commune', code,
                           case when releases.status = 'published' then year else 2027 end,
                           'Appartement', 'Vente', sales_count, median_price_m2,
                           q25_price_m2, q75_price_m2
                    from releases cross join fixture_sales
                """)
                )
                await connection.execute(
                    text("""
                    with dataset as (
                        insert into public.datasets
                            (source_code, version, collected_at, bronze_prefix)
                        values ('dvf', 'fixture-2025', now(), 'test/fixture-2025')
                        returning id
                    )
                    insert into public.publication_datasets (publication_id, dataset_id)
                    select publications.id, dataset.id
                    from public.publications cross join dataset
                    where publications.scope = 'sales' and publications.status = 'published'
                """)
                )
                yield connection
        finally:
            await engine.dispose()

    app.dependency_overrides[get_connection] = get_test_connection
    with TestClient(app) as client:
        yield client


@pytest.mark.integration
def test_sorts_a_filtered_selection_before_paginating(published_data_client: TestClient) -> None:
    response = published_data_client.get(
        "/v1/indicators",
        params={
            "level": "commune",
            "codes": ["01053", "69123", "74010"],
            "year": 2025,
            "sort": "median_price_m2",
            "order": "desc",
            "limit": 1,
            "offset": 1,
        },
    )

    assert response.status_code == 200
    page = response.json()
    assert page["total"] == 3
    assert len(page["items"]) == 1
    assert page["items"][0]["code"] == "69123"
    assert page["items"][0]["median_price_m2"] == 5000
    assert page["publication"]["years"] == [2025, 2024]
    assert page["publication"]["datasets"][0]["version"] == "fixture-2025"
    assert {definition["source"]["code"] for definition in page["indicators"]} == {"dvf"}


@pytest.mark.integration
def test_compares_only_the_same_year_in_input_order(published_data_client: TestClient) -> None:
    codes = ["69123", "01053", "38185", "74010"]
    response = published_data_client.get("/v1/comparison", params={"codes": codes})

    assert response.status_code == 200
    comparison = response.json()
    assert {definition["theme"] for definition in comparison["indicators"]} == {"sales"}
    assert comparison["year"] == 2025
    assert [item["territory"]["code"] for item in comparison["items"]] == codes
    assert [item["status"] for item in comparison["items"]] == [
        "available",
        "low_count",
        "missing",
        "low_count",
    ]
    lyon, bourg, grenoble, annecy = [item["observation"] for item in comparison["items"]]
    assert lyon["median_price_m2"] == 5000
    assert bourg["median_price_m2"] is None
    assert grenoble is None
    assert annecy["q25_price_m2"] is None


@pytest.mark.integration
def test_unknown_commune_returns_a_structured_problem(database_client: TestClient) -> None:
    response = database_client.get("/v1/comparison", params={"codes": ["01053", "99999"]})

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.integration
def test_territory_search_uses_string_codes_and_applies_filter_and_sort(
    database_client: TestClient,
) -> None:
    response = database_client.get(
        "/v1/territories",
        params={"q": "01", "region_code": "84", "sort": "population", "order": "desc", "limit": 1},
    )

    assert response.status_code == 200
    assert [row["code"] for row in response.json()["items"]] == ["01053"]

    response = database_client.get(
        "/v1/territories",
        params={"region_code": "84", "sort": "population", "order": "desc", "limit": 1},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 12
    assert [row["code"] for row in response.json()["items"]] == ["69123"]


@pytest.mark.integration
def test_local_catalogue_documents_unpublished_indicators(database_client: TestClient) -> None:
    response = database_client.get("/v1/catalogue")

    assert response.status_code == 200
    catalogue = response.json()
    assert {"insee-filosofi", "dvf"} <= {item["source"]["code"] for item in catalogue["indicators"]}
    assert catalogue["sales_publication"] is None
    assert any(indicator["unit"] == "€/m²" for indicator in catalogue["indicators"])
