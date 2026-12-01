from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from homepedia_api.settings import get_settings

pytestmark = pytest.mark.integration


@pytest.fixture
def database() -> Iterator[psycopg.Connection]:
    """Connection whose writes are rolled back after the test."""
    url = str(get_settings().database_url.get_secret_value())
    with psycopg.connect(url) as connection:
        yield connection
        connection.rollback()


def add_territory(
    database: psycopg.Connection,
    level: str,
    code: str,
    version: str = "cog-2025",
    parent_code: str | None = None,
) -> None:
    database.execute(
        "insert into public.territories"
        " (geography_version, level, code, name, parent_code, centroid)"
        " values (%s, %s, %s, %s, %s,"
        " extensions.st_setsrid(extensions.st_makepoint(2.35, 48.85), 4326))",
        (version, level, code, f"{level} {code}", parent_code),
    )


def add_vintage(database: psycopg.Connection, code: str) -> None:
    database.execute(
        "insert into public.geography_versions (code, label, valid_from) values (%s, %s, %s)",
        (code, code, "2024-01-01"),
    )


def add_alias(database: psycopg.Connection, alias_code: str, territory_code: str) -> None:
    database.execute(
        "insert into public.territory_code_aliases"
        " (geography_version, alias_code, territory_code, effective_date)"
        " values ('cog-2025', %s, %s, '2019-01-01')",
        (alias_code, territory_code),
    )


def test_keeps_a_region_and_a_departement_that_share_a_code(database: psycopg.Connection) -> None:
    add_territory(database, "region", "11")
    add_territory(database, "departement", "11")

    levels = database.execute(
        "select level from public.territories where code = '11' order by level"
    ).fetchall()
    assert levels == [("departement",), ("region",)]


def test_keeps_the_same_commune_code_in_two_vintages(database: psycopg.Connection) -> None:
    add_vintage(database, "cog-2024")
    add_territory(database, "commune", "01053", version="cog-2024")

    versions = database.execute(
        "select geography_version from public.territories where code = '01053' order by 1"
    ).fetchall()
    assert versions == [("cog-2024",), ("cog-2025",)]


def test_requires_a_parent_commune_for_an_arrondissement(database: psycopg.Connection) -> None:
    add_territory(database, "arrondissement", "69381", parent_code="69123")

    with pytest.raises(psycopg.errors.CheckViolation):
        add_territory(database, "arrondissement", "69382")


def test_resolves_a_former_code_to_a_single_commune(database: psycopg.Connection) -> None:
    add_alias(database, "69159", "69123")

    with pytest.raises(psycopg.errors.UniqueViolation):
        add_alias(database, "69159", "01053")


def test_refuses_an_alias_that_is_still_an_active_code(database: psycopg.Connection) -> None:
    with pytest.raises(psycopg.errors.CheckViolation):
        add_alias(database, "01053", "69123")


def test_allows_one_published_release_per_scope(database: psycopg.Connection) -> None:
    publish = (
        "insert into public.publications (scope, geography_version, status, published_at)"
        " values ('sales', 'cog-2025', 'published', now())"
    )
    database.execute(publish)

    with pytest.raises(psycopg.errors.UniqueViolation):
        database.execute(publish)


def test_lists_only_the_current_vintage(
    database: psycopg.Connection, database_client: TestClient
) -> None:
    add_vintage(database, "cog-2024")
    add_territory(database, "commune", "01053", version="cog-2024")
    database.commit()
    try:
        page = database_client.get("/v1/territories", params={"limit": 100}).json()
    finally:
        database.execute("delete from public.territories where geography_version = 'cog-2024'")
        database.execute("delete from public.geography_versions where code = 'cog-2024'")
        database.commit()

    assert page["total"] == 12
