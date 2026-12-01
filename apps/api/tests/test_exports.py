import csv
import json
from collections.abc import Callable
from io import StringIO

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    "path", ["/v1/exports/territories", "/v1/exports/comparison?codes=01053&codes=69123"]
)
def test_anonymous_export_requires_sign_in(offline_client: TestClient, path: str) -> None:
    response = offline_client.get(path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.integration
def test_csv_exports_every_filtered_commune_and_preserves_codes(
    database_client: TestClient,
    session_headers: Callable[..., dict[str, str]],
) -> None:
    headers = session_headers()
    params = {"region_code": "84", "sort": "code", "order": "asc", "year": 2025}
    response = database_client.get("/v1/exports/territories", params=params, headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    assert "no-store" in response.headers["cache-control"]
    rows = list(csv.DictReader(StringIO(response.text)))
    assert len(rows) == 12
    assert rows[0]["code_insee"] == "01053"
    assert rows[0]["prix_median_eur_m2"] == ""
    assert rows[0]["annee"] == "2025"
    assert json.loads(rows[0]["filtres_json"])["region_code"] == "84"
    assert rows[0]["methode"]
    empty = database_client.get("/v1/exports/territories", params={"q": "zzz"}, headers=headers)
    assert empty.status_code == 200
    assert list(csv.DictReader(StringIO(empty.text))) == []


@pytest.mark.integration
def test_csv_comparison_preserves_public_order_and_values(
    database_client: TestClient,
    session_headers: Callable[..., dict[str, str]],
) -> None:
    headers = session_headers()
    params = {"codes": ["69123", "01053"], "dwelling_type": "Maison", "year": 2025}
    comparison = database_client.get("/v1/comparison", params=params).json()
    response = database_client.get("/v1/exports/comparison", params=params, headers=headers)
    assert response.status_code == 200
    rows = list(csv.DictReader(StringIO(response.text)))
    assert [row["code_insee"] for row in rows] == [
        r["territory"]["code"] for r in comparison["items"]
    ]
    assert all(row["type_logement"] == comparison["dwelling_type"] for row in rows)
    assert all(row["annee"] == str(comparison["year"]) for row in rows)
    assert all(row["ventes_nombre"] == "" for row in rows)
