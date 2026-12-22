from collections.abc import AsyncIterator, Iterator
from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Table, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api import tables
from homepedia_api.db import create_database_engine, get_connection
from homepedia_api.main import create_app
from homepedia_api.public_models import ThemeCode
from homepedia_api.repositories.themes import THEME_REGISTRY
from homepedia_api.services.themes import clear_years_cache
from homepedia_api.settings import get_settings


def test_registry_covers_every_indicator_table_and_theme_code() -> None:
    indicator_tables = {
        name.removeprefix("t_").removesuffix("_indicators")
        for name, value in vars(tables).items()
        if name != "t_indicators"
        and name.startswith("t_")
        and name.endswith("_indicators")
        and isinstance(value, Table)
    }
    theme_codes = set(get_args(ThemeCode))

    assert len(indicator_tables) == 29
    assert set(THEME_REGISTRY) == indicator_tables
    assert theme_codes == indicator_tables
    for code, spec in THEME_REGISTRY.items():
        assert spec.table is getattr(tables, f"t_{code}_indicators")
        assert len(spec.value_columns) >= 1
        assert {"year", "code"} <= set(spec.sort_columns)
        for dim in spec.dimensions:
            assert dim in spec.default_dimensions


def test_rejects_unknown_theme_and_invalid_parameters(offline_client: TestClient) -> None:
    unknown_theme = offline_client.get("/v1/themes/not_a_theme/indicators")
    assert unknown_theme.status_code == 422
    assert unknown_theme.headers["content-type"] == "application/problem+json"

    bad_sort = offline_client.get("/v1/themes/income/indicators", params={"sort": "publication_id"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["errors"][0]["location"] == "query.sort"

    bad_dimension = offline_client.get("/v1/themes/income/indicators", params={"segment": "flat"})
    assert bad_dimension.status_code == 422
    assert bad_dimension.json()["errors"][0]["location"] == "query.segment"

    bad_comp_dim = offline_client.get(
        "/v1/themes/clay_risk/comparison",
        params={"codes": ["01053", "69123"], "dwelling_type": "Maison"},
    )
    assert bad_comp_dim.status_code == 422
    assert bad_comp_dim.json()["errors"][0]["location"] == "query.dwelling_type"

    dup_codes = offline_client.get(
        "/v1/themes/income/comparison", params={"codes": ["01053", "01053"]}
    )
    assert dup_codes.status_code == 422
    assert dup_codes.json()["errors"][0]["location"] == "query.codes"

    dup_themes = offline_client.get(
        "/v1/territories/commune/01053/profile", params={"themes": ["income", "income"]}
    )
    assert dup_themes.status_code == 422
    assert dup_themes.json()["errors"][0]["location"] == "query.themes"


def test_validates_theme_query_before_acquiring_database_connection() -> None:
    def fail_connection() -> None:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app = create_app()
    app.dependency_overrides[get_connection] = fail_connection
    client = TestClient(app)

    bad_sort = client.get("/v1/themes/income/indicators", params={"sort": "publication_id"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["errors"][0]["location"] == "query.sort"

    bad_dim = client.get(
        "/v1/themes/clay_risk/comparison",
        params={"codes": ["01053", "69123"], "segment": "flat"},
    )
    assert bad_dim.status_code == 422
    assert bad_dim.json()["errors"][0]["location"] == "query.segment"


@pytest.mark.parametrize("level", ["national", "departement", "region"])
def test_comparison_rejects_unsupported_level(offline_client: TestClient, level: str) -> None:
    response = offline_client.get(
        "/v1/themes/rents/comparison", params={"level": level, "codes": ["01", "84"]}
    )
    assert response.status_code == 422
    assert response.json()["errors"][0]["location"] == "query.level"


@pytest.mark.parametrize("path", ["/v1/territories", "/v1/themes/sales/indicators"])
def test_explorer_caps_code_filters(offline_client: TestClient, path: str) -> None:
    response = offline_client.get(path, params={"codes": [f"{i:05}" for i in range(121)]})
    assert response.status_code == 422
    assert response.json()["errors"][0]["location"] == "query.codes"


@pytest.fixture
def multi_theme_client() -> Iterator[TestClient]:
    clear_years_cache()
    app = create_app()

    async def get_test_connection() -> AsyncIterator[AsyncConnection]:
        engine = create_database_engine(get_settings().sqlalchemy_url)
        try:
            async with engine.connect() as connection:
                await connection.execute(
                    text("""
                    insert into public.territories
                        (code, level, name, parent_code, centroid)
                    select code, level, name, parent_code,
                           extensions.st_setsrid(extensions.st_makepoint(5.35, 46.10), 4326)
                    from (values
                        ('01', 'departement', 'Ain', null),
                        ('69', 'departement', 'Rhône', null),
                        ('01', 'region', 'Guadeloupe', null),
                        ('84', 'region', 'Auvergne-Rhône-Alpes', null),
                        ('69381', 'arrondissement', 'Lyon 1er', '69123'),
                        ('69382', 'arrondissement', 'Lyon 2e', '69123')
                    ) as v(code, level, name, parent_code)
                    on conflict (geography_version, level, code) do nothing
                """)
                )
                await connection.execute(
                    text("""
                    with pubs as (
                        insert into public.publications
                            (scope, geography_version, status, published_at)
                        values
                            ('income', 'cog-2025', 'published', now()),
                            ('rents', 'cog-2025', 'published', now()),
                            ('energy', 'cog-2025', 'published', now()),
                            ('clay_risk', 'cog-2025', 'published', now()),
                            ('seismic_tri', 'cog-2025', 'published', now()),
                            ('risks', 'cog-2025', 'published', now())
                        returning id, scope
                    ),
                    ds as (
                        insert into public.datasets
                            (source_code, version, collected_at, bronze_prefix)
                        values
                            ('insee-filosofi', 'fixture-2023', now(), 'test/filosofi'),
                            ('loyers', 'fixture-2025', now(), 'test/loyers'),
                            ('rga', 'fixture-2026', now(), 'test/rga'),
                            ('georisques', 'fixture-2026', now(), 'test/georisques')
                        returning id, source_code
                    ),
                    linked as (
                        insert into public.publication_datasets (publication_id, dataset_id)
                        select pubs.id, ds.id
                        from pubs
                        join ds on (
                            (pubs.scope = 'income' and ds.source_code = 'insee-filosofi')
                            or (pubs.scope = 'rents' and ds.source_code = 'loyers')
                            or (pubs.scope = 'clay_risk' and ds.source_code = 'rga')
                            or (pubs.scope = 'seismic_tri' and ds.source_code = 'georisques')
                        )
                    ),
                    ins_income as (
                        insert into public.income_indicators
                            (publication_id, geography_version, level, code, year,
                             median_living_standard, poverty_rate)
                        select id, 'cog-2025', v.level, v.code, v.year,
                               v.median_living_standard, v.poverty_rate
                        from pubs
                        cross join (
                            values
                                ('commune', '01053', 2023, 22100::numeric, 16.5::numeric),
                                ('commune', '69123', 2023, 25400::numeric, 14.1::numeric),
                                ('commune', '07186', 2023, 21000::numeric, null::numeric),
                                ('commune', '01053', 2022, 21500::numeric, 16.9::numeric),
                                ('departement', '01', 2023, 24800::numeric, 10.9::numeric),
                                ('region', '01', 2023, 20200::numeric, 11.9::numeric),
                                ('arrondissement', '69381', 2023, 28700::numeric, 9.8::numeric)
                        ) as v(level, code, year, median_living_standard, poverty_rate)
                        where pubs.scope = 'income'
                    ),
                    ins_rents as (
                        insert into public.rents_indicators
                            (publication_id, geography_version, level, code, year, segment,
                             rent_m2, rent_m2_low, rent_m2_high, estimated_on, observations)
                        select id, 'cog-2025', 'commune', v.code, 2025, v.segment,
                               v.rent_m2, v.rent_low, v.rent_high, v.estimated_on, v.obs
                        from pubs
                        cross join (
                            values
                                ('01053', 'flat', 10.50::numeric, 8.90::numeric,
                                 12.10::numeric, 'commune', 420),
                                ('01053', 'house', 9.20::numeric, 7.80::numeric,
                                 10.60::numeric, 'maille', 85),
                                ('69123', 'flat', 15.80::numeric, 13.50::numeric,
                                 18.10::numeric, 'commune', 9400)
                        ) as v(code, segment, rent_m2, rent_low, rent_high, estimated_on, obs)
                        where pubs.scope = 'rents'
                    ),
                    ins_energy as (
                        insert into public.energy_indicators
                            (publication_id, geography_version, level, code, year, dwelling_type,
                             diagnoses, label_a, label_b, label_c, label_d,
                             label_e, label_f, label_g, median_primary_energy_m2)
                        select id, 'cog-2025', 'commune', v.code, v.year, v.dwelling_type,
                               v.diagnoses, v.la, v.lb, v.lc, v.ld, v.le, v.lf, v.lg, v.med
                        from pubs
                        cross join (
                            values
                                ('69123', 2025, 'Maison', 50, 5, 10, 15, 10,
                                 5, 3, 2, 176.0::numeric),
                                ('69123', 2025, 'Appartement', 50, 5, 10, 15, 10,
                                 5, 3, 2, 195.0::numeric),
                                ('69123', 2026, 'Appartement', 50, 5, 10, 15, 10,
                                 5, 3, 2, 185.5::numeric),
                                ('01053', 2026, 'Appartement', 3, 0, 0, 1, 1,
                                 1, 0, 0, null::numeric)
                        ) as v(code, year, dwelling_type, diagnoses, la, lb, lc, ld, le,
                               lf, lg, med)
                        where pubs.scope = 'energy'
                    ),
                    ins_clay as (
                        insert into public.clay_risk_indicators
                            (publication_id, geography_version, level, code, year, buildings,
                             high_exposure_pct, medium_exposure_pct, low_exposure_pct,
                             no_exposure_pct, exposure_class)
                        select id, 'cog-2025', 'commune', v.code, 2026, v.buildings,
                               v.high_pct, v.med_pct, v.low_pct, v.none_pct, v.cls
                        from pubs
                        cross join (
                            values
                                ('01053', 12000, 15.25::numeric, 40.00::numeric,
                                 30.00::numeric, 14.75::numeric, 'moyen'),
                                ('69123', 45000, 2.50::numeric, 10.50::numeric,
                                 25.00::numeric, 62.00::numeric, 'nulle')
                        ) as v(code, buildings, high_pct, med_pct, low_pct, none_pct, cls)
                        where pubs.scope = 'clay_risk'
                    ),
                    ins_seismic as (
                        insert into public.seismic_tri_indicators
                            (publication_id, geography_version, level, code, year,
                             seismic_zone, seismic_label, in_flood_tri, tri_count)
                        select id, 'cog-2025', 'commune', v.code, 2026,
                               v.sz, v.sl, v.tri, v.tri_count
                        from pubs
                        cross join (
                            values
                                ('01053', 3, 'Modérée', false, 0),
                                ('69123', 2, 'Faible', true, 1)
                        ) as v(code, sz, sl, tri, tri_count)
                        where pubs.scope = 'seismic_tri'
                    )
                    insert into public.risks_indicators
                        (publication_id, geography_version, level, code, year,
                         disaster_orders, flood_orders, drought_orders, ground_movement_orders,
                         last_disaster_year, prevention_plans, flood_prevention_plans,
                         in_flood_atlas, flood_risk, ground_movement_risk, earthquake_risk,
                         wildfire_risk, industrial_risk, nuclear_risk, dam_failure_risk)
                    select id, 'cog-2025', 'commune', '01053', 2026,
                           0, 0, 0, 0, null, 1, 1,
                           true, true, false, true, false, false, false, false
                    from pubs
                    where pubs.scope = 'risks'
                """)
                )
                yield connection
        finally:
            await engine.dispose()

    app.dependency_overrides[get_connection] = get_test_connection
    with TestClient(app) as client:
        yield client
    clear_years_cache()


@pytest.mark.integration
def test_lists_all_29_themes_and_enriches_catalogue(multi_theme_client: TestClient) -> None:
    response = multi_theme_client.get("/v1/themes")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 29
    by_code = {item["theme"]: item for item in items}

    assert by_code["income"]["publication"]["years"] == [2023, 2022]
    assert by_code["income"]["publication"]["datasets"][0]["version"] == "fixture-2023"
    assert by_code["clay_risk"]["publication"]["years"] == [2026]
    assert by_code["seismic_tri"]["publication"]["years"] == [2026]
    assert by_code["sales"]["publication"] is None
    assert all(len(item["indicators"]) >= 1 for item in items)

    filtered = multi_theme_client.get("/v1/themes", params={"category": "environment_risks"})
    assert filtered.status_code == 200
    assert {item["theme"] for item in filtered.json()["items"]} == {
        "risks",
        "clay_risk",
        "seismic_tri",
        "radon",
        "water",
        "coastline",
        "consumption",
    }

    catalogue = multi_theme_client.get("/v1/catalogue").json()
    assert len(catalogue["themes"]) == 29
    assert catalogue["sales_publication"] is None
    # Catalogue themes reference indicator codes without duplicating full IndicatorDefinition rows.
    cat_by_code = {item["theme"]: item for item in catalogue["themes"]}
    assert "indicators" not in cat_by_code["income"]
    assert set(cat_by_code["income"]["indicator_codes"]) == {
        "median_living_standard",
        "poverty_rate",
    }


@pytest.mark.integration
def test_queries_paginated_theme_indicators_with_sort_nulls_last_and_dimensions(
    multi_theme_client: TestClient,
) -> None:
    # Non-dimensional theme with statistical secrecy NULL preserved and sorted last.
    response = multi_theme_client.get(
        "/v1/themes/income/indicators",
        params={
            "level": "commune",
            "year": 2023,
            "sort": "poverty_rate",
            "order": "desc",
            "limit": 2,
            "offset": 0,
        },
    )
    assert response.status_code == 200
    page = response.json()
    assert page["theme"] == "income"
    assert page["total"] == 3
    assert [row["code"] for row in page["items"]] == ["01053", "69123"]
    assert page["items"][0]["dimensions"] == {}
    assert page["items"][0]["values"] == {"median_living_standard": 22100.0, "poverty_rate": 16.5}

    second_page = multi_theme_client.get(
        "/v1/themes/income/indicators",
        params={
            "level": "commune",
            "year": 2023,
            "sort": "poverty_rate",
            "order": "desc",
            "limit": 2,
            "offset": 2,
        },
    ).json()
    assert len(second_page["items"]) == 1
    assert second_page["items"][0]["code"] == "07186"
    assert second_page["items"][0]["values"]["poverty_rate"] is None

    # Short-circuit when filtering by a level not published by the theme.
    unsupported_level = multi_theme_client.get(
        "/v1/themes/clay_risk/indicators", params={"level": "national"}
    ).json()
    assert unsupported_level["items"] == []
    assert unsupported_level["total"] == 0
    assert unsupported_level["publication"] is not None

    # Dimensional theme (`rents` with `segment`).
    rents = multi_theme_client.get(
        "/v1/themes/rents/indicators",
        params={"segment": "flat", "sort": "rent_m2", "order": "desc"},
    ).json()
    assert rents["total"] == 2
    assert [row["code"] for row in rents["items"]] == ["69123", "01053"]
    assert rents["items"][0]["dimensions"] == {"segment": "flat"}
    assert rents["items"][0]["values"]["rent_m2"] == 15.8

    # Booleans and true zeros preserved (`risks` and `seismic_tri`).
    risks = multi_theme_client.get("/v1/themes/risks/indicators", params={"code": "01053"}).json()
    assert risks["items"][0]["values"]["disaster_orders"] == 0
    assert risks["items"][0]["values"]["last_disaster_year"] is None
    assert risks["items"][0]["values"]["flood_risk"] is True
    assert risks["items"][0]["values"]["wildfire_risk"] is False

    seismic = multi_theme_client.get(
        "/v1/themes/seismic_tri/indicators", params={"codes": ["01053", "69123"]}
    ).json()
    assert seismic["total"] == 2


@pytest.mark.integration
@pytest.mark.parametrize(
    ("level", "codes", "median"),
    [
        ("commune", ["38185", "01053"], 22100),
        ("departement", ["69", "01"], 24800),
        ("region", ["84", "01"], 20200),
        ("arrondissement", ["69382", "69381"], 28700),
    ],
)
def test_comparison_scopes_territories_and_observations_to_the_shared_level(
    multi_theme_client: TestClient, level: str, codes: list[str], median: int
) -> None:
    response = multi_theme_client.get(
        "/v1/themes/income/comparison", params={"level": level, "codes": codes}
    )
    assert response.status_code == 200
    rows = response.json()["items"]
    assert [row["territory"]["code"] for row in rows] == codes
    assert all(row["territory"]["level"] == level for row in rows)
    assert rows[0]["status"] == "missing"
    assert rows[1]["observation"]["level"] == level
    assert rows[1]["observation"]["values"]["median_living_standard"] == median


@pytest.mark.integration
def test_comparison_rejects_codes_only_known_at_another_level(
    multi_theme_client: TestClient,
) -> None:
    response = multi_theme_client.get(
        "/v1/themes/income/comparison", params={"level": "region", "codes": ["01", "69"]}
    )
    assert response.status_code == 404


@pytest.mark.integration
@pytest.mark.parametrize("path", ["/v1/territories", "/v1/themes/income/indicators"])
def test_explorer_accepts_a_full_page_of_exact_codes(
    multi_theme_client: TestClient, path: str
) -> None:
    codes = ["01", *[str(code) for code in range(100, 219)]]
    response = multi_theme_client.get(
        path, params={"level": "departement", "codes": codes, "limit": 120}
    )
    assert response.status_code == 200
    assert [item["code"] for item in response.json()["items"]] == ["01"]
    assert response.json()["total"] == 1


@pytest.mark.integration
def test_compares_communes_across_any_theme_preserving_order_and_statuses(
    multi_theme_client: TestClient,
) -> None:
    # Rents defaults to segment="flat", 38185 has no row -> missing.
    rents = multi_theme_client.get(
        "/v1/themes/rents/comparison", params={"codes": ["69123", "38185", "01053"]}
    )
    assert rents.status_code == 200
    payload = rents.json()
    assert payload["year"] == 2025
    assert payload["dimensions"] == {"segment": "flat"}
    assert [row["territory"]["code"] for row in payload["items"]] == ["69123", "38185", "01053"]
    assert [row["status"] for row in payload["items"]] == ["available", "missing", "available"]
    assert payload["items"][1]["observation"] is None

    # Energy marks <5 diagnoses (null median) as low_count.
    energy = multi_theme_client.get(
        "/v1/themes/energy/comparison", params={"codes": ["69123", "01053", "38185"]}
    ).json()
    assert energy["dimensions"] == {"dwelling_type": "Appartement"}
    assert [row["status"] for row in energy["items"]] == ["available", "low_count", "missing"]
    assert energy["items"][1]["observation"]["values"]["median_primary_energy_m2"] is None

    # Clay risk comparison.
    clay = multi_theme_client.get(
        "/v1/themes/clay_risk/comparison", params={"codes": ["01053", "69123"]}
    ).json()
    assert [row["observation"]["values"]["exposure_class"] for row in clay["items"]] == [
        "moyen",
        "nulle",
    ]

    # Unknown commune returns 404 RFC 9457 Problem.
    missing = multi_theme_client.get(
        "/v1/themes/income/comparison", params={"codes": ["01053", "99999"]}
    )
    assert missing.status_code == 404
    assert missing.headers["content-type"] == "application/problem+json"


@pytest.mark.integration
def test_profile_uses_latest_year_per_dimension_unless_year_is_explicit(
    multi_theme_client: TestClient,
) -> None:
    path = "/v1/territories/commune/69123/profile"
    entry = multi_theme_client.get(path, params={"themes": "energy"}).json()["themes"][0]
    assert entry["year"] == 2026
    assert [(row["dimensions"]["dwelling_type"], row["year"]) for row in entry["observations"]] == [
        ("Appartement", 2026),
        ("Maison", 2025),
    ]
    requested = multi_theme_client.get(path, params={"themes": "energy", "year": 2026})
    assert [
        row["dimensions"]["dwelling_type"] for row in requested.json()["themes"][0]["observations"]
    ] == ["Appartement"]


@pytest.mark.integration
def test_builds_territory_profile_across_themes_and_years(
    multi_theme_client: TestClient,
) -> None:
    response = multi_theme_client.get(
        "/v1/territories/commune/01053/profile",
        params={"themes": ["income", "rents", "clay_risk", "seismic_tri", "sales"]},
    )
    assert response.status_code == 200
    profile = response.json()
    assert profile["territory"]["code"] == "01053"
    assert profile["year"] is None

    by_theme = {entry["theme"]: entry for entry in profile["themes"]}
    assert by_theme["income"]["status"] == "available"
    assert by_theme["income"]["year"] == 2023
    assert len(by_theme["income"]["observations"]) == 1

    # Rents has 2 segments (`flat`, `house`) for 01053 in 2025.
    assert by_theme["rents"]["status"] == "available"
    assert by_theme["rents"]["year"] == 2025
    assert [obs["dimensions"]["segment"] for obs in by_theme["rents"]["observations"]] == [
        "flat",
        "house",
    ]

    assert by_theme["clay_risk"]["status"] == "available"
    assert by_theme["seismic_tri"]["status"] == "available"
    assert by_theme["sales"]["status"] == "unpublished"

    # Explicit year filter selects 2022 for income and marks 2025-only rents as missing.
    year_filtered = multi_theme_client.get(
        "/v1/territories/commune/01053/profile",
        params={"themes": ["income", "rents"], "year": 2022},
    ).json()
    by_theme_2022 = {entry["theme"]: entry for entry in year_filtered["themes"]}
    assert year_filtered["year"] == 2022
    assert by_theme_2022["income"]["status"] == "available"
    assert by_theme_2022["income"]["observations"][0]["values"]["median_living_standard"] == 21500.0
    assert by_theme_2022["rents"]["status"] == "missing"
    assert by_theme_2022["rents"]["observations"] == []

    # Non-commune territory profile marks commune-only themes as missing without querying them.
    dept = multi_theme_client.get(
        "/v1/territories/departement/01/profile",
        params={"themes": ["income", "clay_risk", "seismic_tri", "sales"]},
    )
    assert dept.status_code == 200
    dept_by_theme = {entry["theme"]: entry for entry in dept.json()["themes"]}
    assert dept_by_theme["income"]["status"] == "available"
    assert dept_by_theme["income"]["observations"][0]["values"]["median_living_standard"] == 24800.0
    assert dept_by_theme["clay_risk"]["status"] == "missing"
    assert dept_by_theme["seismic_tri"]["status"] == "missing"
    assert dept_by_theme["sales"]["status"] == "unpublished"

    # Unknown territory returns 404.
    unknown = multi_theme_client.get("/v1/territories/commune/99999/profile")
    assert unknown.status_code == 404
    assert unknown.headers["content-type"] == "application/problem+json"


@pytest.mark.integration
def test_every_registered_theme_executes_cleanly_against_postgresql(
    database_client: TestClient,
) -> None:
    for theme in THEME_REGISTRY:
        response = database_client.get(f"/v1/themes/{theme}/indicators", params={"limit": 5})
        assert response.status_code == 200
        payload = response.json()
        assert payload["theme"] == theme
        assert payload["items"] == []
        assert payload["total"] == 0
        assert len(payload["indicators"]) >= 1


@pytest.mark.integration
def test_every_theme_table_query_executes_with_active_publication() -> None:
    app = create_app()

    async def get_all_published_connection() -> AsyncIterator[AsyncConnection]:
        engine = create_database_engine(get_settings().sqlalchemy_url)
        try:
            async with engine.connect() as connection:
                for theme in THEME_REGISTRY:
                    await connection.execute(
                        text("""
                        insert into public.publications
                            (scope, geography_version, status, published_at)
                        values (:scope, 'cog-2025', 'published', now())
                    """),
                        {"scope": theme},
                    )
                yield connection
        finally:
            await engine.dispose()

    app.dependency_overrides[get_connection] = get_all_published_connection
    with TestClient(app) as client:
        profile = client.get("/v1/territories/commune/01053/profile")
        assert profile.status_code == 200
        assert len(profile.json()["themes"]) == 29
        assert all(entry["status"] == "missing" for entry in profile.json()["themes"])

        for theme, spec in THEME_REGISTRY.items():
            first_metric = spec.value_columns[0]
            res = client.get(
                f"/v1/themes/{theme}/indicators",
                params={"level": "commune", "sort": first_metric, "order": "asc", "limit": 5},
            )
            assert res.status_code == 200
            assert res.json()["publication"] is not None

            comp = client.get(
                f"/v1/themes/{theme}/comparison",
                params={"codes": ["01053", "69123"]},
            )
            assert comp.status_code == 200
            assert [row["status"] for row in comp.json()["items"]] == ["missing", "missing"]
