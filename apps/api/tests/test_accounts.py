import csv
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from io import StringIO
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from homepedia_api.auth import AdminDep, Principal
from homepedia_api.db import get_connection
from homepedia_api.main import create_app
from homepedia_api.settings import Settings

ISSUER = "https://homepedia-test.clerk.accounts.dev"
WEB_ORIGIN = "https://homepedia.test"
SAVED_SELECTIONS = "/v1/saved-selections"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", SAVED_SELECTIONS),
        ("POST", SAVED_SELECTIONS),
        ("DELETE", f"{SAVED_SELECTIONS}/{uuid4()}"),
    ],
)
def test_saved_routes_reject_missing_bearer(
    offline_client: TestClient, method: str, path: str
) -> None:
    response = offline_client.request(method, path, headers={"Cookie": "__session=cookie-only"})

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.headers["Content-Type"] == "application/problem+json"


def test_invalid_or_expired_session_is_rejected(
    offline_client: TestClient, session_headers: Callable[..., dict[str, str]]
) -> None:
    for headers in (
        {"Authorization": "Bearer invalid"},
        session_headers(exp=datetime.now(UTC) - timedelta(minutes=1)),
        session_headers(azp="https://another-site.test"),
        session_headers(iss="https://another-issuer.test"),
        session_headers(sts="pending"),
    ):
        response = offline_client.get(SAVED_SELECTIONS, headers=headers)
        assert response.status_code == 401


def test_private_route_requires_complete_clerk_configuration(offline_client: TestClient) -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql://test:test@localhost/test",
        clerk_jwt_key="",
        clerk_issuer=ISSUER,
        clerk_authorized_parties=[WEB_ORIGIN],
    )
    with patch("homepedia_api.auth.get_settings", return_value=settings):
        response = offline_client.get(SAVED_SELECTIONS, headers={"Authorization": "Bearer invalid"})

    assert response.status_code == 401


def test_admin_dependency_requires_signed_application_role(
    session_headers: Callable[..., dict[str, str]],
) -> None:
    app = create_app()

    @app.get("/admin-test")
    async def get_admin(principal: AdminDep) -> Principal:
        return principal

    client = TestClient(app)

    assert client.get("/admin-test").status_code == 401
    basic = client.get("/admin-test", headers=session_headers(role="admin", org_role="org:admin"))
    assert basic.status_code == 403
    admin = client.get("/admin-test", headers=session_headers(homepedia_role="admin"))
    assert admin.status_code == 200
    assert admin.json() == {"subject": "user_test", "is_admin": True}


def test_save_rejects_client_supplied_owner(
    offline_client: TestClient, session_headers: Callable[..., dict[str, str]]
) -> None:
    response = offline_client.post(
        SAVED_SELECTIONS,
        headers=session_headers(),
        json={"name": "Search", "selection": {}, "owner_subject": "user_someone_else"},
    )

    assert response.status_code == 422
    assert response.json()["errors"][0]["location"] == "body.owner_subject"


@pytest.mark.parametrize(
    "selection",
    [
        {"level": "departement", "selected": "69123"},
        {"level": "region", "compare": ["84", "971"]},
        {"level": "arrondissement", "compare": ["69381", "2B123"]},
        {"level": "commune", "compare": ["01"]},
        {"level": "region", "compare": ["01", "01"]},
    ],
)
def test_saved_selection_rejects_invalid_codes(
    offline_client: TestClient,
    session_headers: Callable[..., dict[str, str]],
    selection: dict[str, object],
) -> None:
    response = offline_client.post(
        SAVED_SELECTIONS,
        headers=session_headers(),
        json={"name": "Search", "selection": selection},
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["location"] == "body.selection"


@pytest.mark.integration
def test_saved_selection_round_trip_is_private(
    database_client: TestClient, session_headers: Callable[..., dict[str, str]]
) -> None:
    owner = session_headers(f"user_{uuid4()}")
    other_user = session_headers(f"user_{uuid4()}", homepedia_role="admin")
    selection = {
        "level": "departement",
        "theme": "income",
        "segment": "flat",
        "q": " ain ",
        "department": "01",
        "period": 2024,
        "property": "Maison",
        "sale": "Vente",
        "sort": "metric",
        "order": "desc",
        "page": 2,
        "selected": "01",
        "compare": ["01", "2B", "971"],
        "view": "compare",
        "chart": "history",
        "indicator": "median_living_standard",
    }
    created = database_client.post(
        SAVED_SELECTIONS, headers=owner, json={"name": "  My comparison  ", "selection": selection}
    )
    assert created.status_code == 201
    assert created.headers["Cache-Control"] == "no-store"
    save = created.json()
    assert save["name"] == "My comparison"
    assert save["selection"] == selection
    assert "owner_subject" not in save
    delete_path = f"{SAVED_SELECTIONS}/{save['id']}"

    try:
        private_list = database_client.get(SAVED_SELECTIONS, headers=owner)
        assert private_list.json()["items"] == [save]
        assert database_client.get(SAVED_SELECTIONS, headers=other_user).json()["items"] == []
        delete_from_other_account = database_client.delete(delete_path, headers=other_user)
        assert delete_from_other_account.status_code == 404
        assert database_client.get(SAVED_SELECTIONS, headers=owner).json()["items"] == [save]
    finally:
        deleted = database_client.delete(delete_path, headers=owner)

    assert deleted.status_code == 204
    assert database_client.get(SAVED_SELECTIONS, headers=owner).json()["items"] == []


@pytest.mark.integration
def test_restored_selection_and_csv_use_the_current_publication(
    database_client: TestClient, session_headers: Callable[..., dict[str, str]]
) -> None:
    app = database_client.app
    assert isinstance(app, FastAPI)
    owner = session_headers(f"user_{uuid4()}")
    params = {"codes": ["74010", "01053"], "year": 2025}
    publication_id = 70001
    annecy_price = 3600

    async def get_test_publication(request: Request) -> AsyncIterator[AsyncConnection]:
        engine: AsyncEngine = request.app.state.engine
        async with engine.connect() as connection:
            await connection.execute(
                text(
                    "update publications set status = 'withdrawn' "
                    "where scope = 'sales' and status = 'published'"
                )
            )
            await connection.execute(
                text("""
                with release as (
                    insert into publications
                        (id, scope, geography_version, status, published_at)
                    overriding system value
                    values (:publication_id, 'sales', 'cog-2025', 'published', now())
                    returning id
                )
                insert into sales_indicators
                    (publication_id, geography_version, level, code, year,
                     dwelling_type, sale_type, sales_count, median_price_m2)
                select id, 'cog-2025', 'commune', code, 2025, 'Appartement', 'Vente', 12, price
                from release cross join
                    (values ('74010', :annecy_price), ('01053', 2700)) as data(code, price)
                """),
                {"publication_id": publication_id, "annecy_price": annecy_price},
            )
            yield connection

    app.dependency_overrides[get_connection] = get_test_publication
    try:
        initial = database_client.get("/v1/comparison", params=params)
        assert initial.status_code == 200
        assert initial.json()["items"][0]["observation"]["median_price_m2"] == 3600
    finally:
        del app.dependency_overrides[get_connection]

    created = database_client.post(
        SAVED_SELECTIONS,
        headers=owner,
        json={
            "name": "Annecy and Bourg-en-Bresse",
            "selection": {"compare": params["codes"], "period": params["year"], "view": "compare"},
        },
    )
    assert created.status_code == 201
    saved_id = created.json()["id"]

    publication_id = 70002
    annecy_price = 5100
    app.dependency_overrides[get_connection] = get_test_publication
    try:
        restored = database_client.get(SAVED_SELECTIONS, headers=owner).json()["items"][0]
        selection = restored["selection"]
        restored_params = {"codes": selection["compare"], "year": selection["period"]}

        response = database_client.get("/v1/comparison", params=restored_params)
        assert response.status_code == 200
        results = response.json()
        assert results["publication"]["id"] == str(publication_id)
        comparison = [
            (item["territory"]["code"], item["observation"]["median_price_m2"])
            for item in results["items"]
        ]
        assert comparison == [("74010", 5100), ("01053", 2700)]

        export = database_client.get(
            "/v1/exports/comparison", params=restored_params, headers=owner
        )
        assert export.status_code == 200
        rows = list(csv.DictReader(StringIO(export.text)))
        assert {(row["annee"], row["publication"]) for row in rows} == {("2025", "70002")}
        assert [(row["code_insee"], float(row["prix_median_eur_m2"])) for row in rows] == comparison
    finally:
        del app.dependency_overrides[get_connection]
        deleted = database_client.delete(f"{SAVED_SELECTIONS}/{saved_id}", headers=owner)
        assert deleted.status_code == 204
