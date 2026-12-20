import asyncio
import json
import time
from collections.abc import AsyncGenerator, Callable, Iterator
from contextlib import asynccontextmanager

import httpx2
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextResourceContents
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from homepedia_api.db import create_database_engine
from homepedia_api.main import create_configured_app
from homepedia_api.mcp.server import READ_SCOPE, create_server
from homepedia_api.services.themes import clear_years_cache
from homepedia_api.settings import get_settings


@pytest.fixture
def token_factory(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[..., str]]:
    get_settings.cache_clear()
    monkeypatch.setenv("MCP_RESOURCE_URL", "https://api.example.test/mcp")
    monkeypatch.setenv("MCP_ISSUER_URL", "https://auth.example.test/oauth")
    monkeypatch.setenv("MCP_JWKS_URL", "https://auth.example.test/jwks.json")
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = json.loads(RSAAlgorithm.to_jwk(key.public_key()))
    public.update(kid="test-key", alg="RS256")

    def get_keys(client: jwt.PyJWKClient) -> dict[str, list[dict[str, str]]]:
        assert client.uri == "https://auth.example.test/jwks.json"
        return {"keys": [public]}

    monkeypatch.setattr(jwt.PyJWKClient, "fetch_data", get_keys)

    def issue(**overrides: str | int) -> str:
        claims = {
            "iss": "https://auth.example.test/oauth",
            "aud": "https://api.example.test/mcp",
            "sub": "test-subject",
            "exp": int(time.time()) + 600,
            "scope": READ_SCOPE,
        }
        claims.update(overrides)
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-key"})

    yield issue
    get_settings.cache_clear()


@asynccontextmanager
async def web_client() -> AsyncGenerator[httpx2.AsyncClient]:
    app = create_configured_app()
    async with (
        app.router.lifespan_context(app),
        httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="https://api.example.test"
        ) as http,
    ):
        yield http


def test_discovery_and_token_checks(
    token_factory: Callable[..., str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("DATABASE_URL", "postgresql://test:test@127.0.0.1/test")

    async def verify() -> None:
        async with web_client() as http:
            metadata_url = "/.well-known/oauth-protected-resource/mcp"
            missing = await http.post("/mcp")
            assert missing.status_code == 401
            assert metadata_url in missing.headers["www-authenticate"]
            metadata = (await http.get(metadata_url)).json()
            assert metadata["resource"] == "https://api.example.test/mcp"
            assert metadata["authorization_servers"] == ["https://auth.example.test/oauth"]
            assert metadata["scopes_supported"] == [READ_SCOPE]

            valid = token_factory()
            body, signature = valid.rsplit(".", 1)
            forged = f"{body}.{'A' if signature[0] != 'A' else 'B'}{signature[1:]}"
            for token in (
                forged,
                "invalid",
                token_factory(aud="https://different.example.test/mcp"),
                token_factory(iss="https://different.example.test"),
                token_factory(exp=1),
            ):
                response = await http.post("/mcp", headers={"Authorization": f"Bearer {token}"})
                assert response.status_code == 401

            scope = token_factory(scope="other:read")
            response = await http.post("/mcp", headers={"Authorization": f"Bearer {scope}"})
            assert response.status_code == 403
            assert (await http.get("/health")).status_code == 200
            assert (await http.post("/health")).status_code == 405
            unknown = await http.get("/v1/unknown")
            assert unknown.headers["content-type"] == "application/problem+json"

            http.headers["Authorization"] = f"Bearer {valid}"
            transport = streamable_http_client("https://api.example.test/mcp", http_client=http)
            async with Client(transport) as client:
                tools = (await client.list_tools()).tools
                assert {tool.name for tool in tools} == {
                    "get_catalogue",
                    "list_territories",
                    "list_indicators",
                    "compare_communes",
                    "list_themes",
                    "list_theme_indicators",
                    "compare_theme_territories",
                    "get_territory_profile",
                    "list_urban_planning_zones",
                }
                assert all(tool.annotations and tool.annotations.read_only_hint for tool in tools)

    asyncio.run(verify())


@pytest.mark.integration
def test_sdk_matches_public_api_on_local_dataset(token_factory: Callable[..., str]) -> None:
    async def verify() -> None:
        async with web_client() as http:
            http.headers["Authorization"] = f"Bearer {token_factory()}"
            transport = streamable_http_client("https://api.example.test/mcp", http_client=http)
            async with Client(transport) as client:
                calls = [
                    ("get_catalogue", {}, "/v1/catalogue"),
                    (
                        "list_territories",
                        {"filters": {"q": "lyon"}, "limit": 2},
                        "/v1/territories?q=lyon&limit=2",
                    ),
                    (
                        "list_indicators",
                        {"filters": {"level": "commune", "code": "69123"}, "limit": 2},
                        "/v1/indicators?level=commune&code=69123&limit=2",
                    ),
                    (
                        "compare_communes",
                        {"selection": {"codes": ["01053", "69123"]}},
                        "/v1/comparison?codes=01053&codes=69123",
                    ),
                    ("list_themes", {}, "/v1/themes"),
                    (
                        "list_theme_indicators",
                        {"theme": "income", "filters": {"level": "commune", "code": "69123"}},
                        "/v1/themes/income/indicators?level=commune&code=69123",
                    ),
                    (
                        "compare_theme_territories",
                        {"theme": "rents", "selection": {"codes": ["01053", "69123"]}},
                        "/v1/themes/rents/comparison?codes=01053&codes=69123",
                    ),
                    (
                        "get_territory_profile",
                        {"level": "commune", "code": "69123", "themes": ["income", "risks"]},
                        "/v1/territories/commune/69123/profile?themes=income&themes=risks",
                    ),
                    (
                        "list_urban_planning_zones",
                        {"commune": "01053"},
                        "/v1/urban-planning/zones?commune=01053",
                    ),
                ]
                catalogue = None
                themes_payload = None
                for tool, args, path in calls:
                    result = await client.call_tool(tool, args)
                    http_result = await http.get(path)
                    assert http_result.status_code == 200
                    assert not result.is_error
                    assert result.structured_content == http_result.json()
                    if tool == "get_catalogue":
                        catalogue = result.structured_content
                    if tool == "list_themes":
                        themes_payload = result.structured_content

                sales_uri = "homepedia://catalogue/sales"
                themes_uri = "homepedia://catalogue/themes"
                assert {
                    str(resource.uri) for resource in (await client.list_resources()).resources
                } == {sales_uri, themes_uri}
                contents = (await client.read_resource(sales_uri)).contents
                assert len(contents) == 1
                assert isinstance(contents[0], TextResourceContents)
                assert json.loads(contents[0].text) == catalogue

                themes_contents = (await client.read_resource(themes_uri)).contents
                assert len(themes_contents) == 1
                assert isinstance(themes_contents[0], TextResourceContents)
                assert json.loads(themes_contents[0].text) == themes_payload

                invalid = await client.call_tool("list_territories", {"limit": 121})
                assert invalid.is_error
                missing = await client.call_tool(
                    "compare_communes", {"selection": {"codes": ["01053", "ZZZ"]}}
                )
                assert missing.is_error
                bad_sort = await client.call_tool(
                    "list_theme_indicators",
                    {"theme": "income", "filters": {"sort": "unknown_col"}},
                )
                assert bad_sort.is_error
                missing_territory = await client.call_tool(
                    "get_territory_profile", {"level": "commune", "code": "99999"}
                )
                assert missing_territory.is_error
                dup_themes = await client.call_tool(
                    "get_territory_profile",
                    {"level": "commune", "code": "01053", "themes": ["income", "income"]},
                )
                assert dup_themes.is_error
                assert "UnexpectedToolError" not in str(dup_themes.content)
                empty_label = await client.call_tool(
                    "list_urban_planning_zones",
                    {"commune": "01053", "label": ""},
                )
                assert empty_label.is_error
                assert "UnexpectedToolError" not in str(empty_label.content)
                oversized_geom = await client.call_tool(
                    "list_urban_planning_zones",
                    {"commune": "01053", "include_geometry": True, "limit": 50},
                )
                assert oversized_geom.is_error

    asyncio.run(verify())


@pytest.mark.integration
def test_mcp_tools_match_http_api_on_published_multi_theme_and_zoning_data(
    token_factory: Callable[..., str],
) -> None:
    clear_years_cache()

    async def verify() -> None:
        engine: AsyncEngine = create_database_engine(get_settings().sqlalchemy_url)
        try:
            async with engine.connect() as conn:
                await conn.execute(
                    text("""
                    with pubs as (
                        insert into public.publications
                            (scope, geography_version, status, published_at)
                        values
                            ('income', 'cog-2025', 'published', now()),
                            ('energy', 'cog-2025', 'published', now()),
                            ('risks', 'cog-2025', 'published', now()),
                            ('zoning', 'cog-2025', 'published', now())
                        returning id, scope
                    ),
                    ins_income as (
                        insert into public.income_indicators
                            (publication_id, geography_version, level, code, year,
                             median_living_standard, poverty_rate)
                        select id, 'cog-2025', 'commune', v.code, 2023, v.med, v.pov
                        from pubs
                        cross join (
                            values
                                ('01053', 22100::numeric, null::numeric),
                                ('69123', 25400::numeric, 14.1::numeric)
                        ) as v(code, med, pov)
                        where pubs.scope = 'income'
                    ),
                    ins_energy as (
                        insert into public.energy_indicators
                            (publication_id, geography_version, level, code, year, dwelling_type,
                             diagnoses, label_a, label_b, label_c, label_d,
                             label_e, label_f, label_g, median_primary_energy_m2)
                        select id, 'cog-2025', 'commune', v.code, 2026, 'Appartement',
                               v.diag, v.la, v.lb, v.lc, v.ld, v.le, v.lf, v.lg, v.med
                        from pubs
                        cross join (
                            values
                                ('69123', 50, 5, 10, 15, 10, 5, 3, 2, 185.5::numeric),
                                ('01053', 3, 0, 0, 1, 1, 1, 0, 0, null::numeric)
                        ) as v(code, diag, la, lb, lc, ld, le, lf, lg, med)
                        where pubs.scope = 'energy'
                    ),
                    ins_risks as (
                        insert into public.risks_indicators
                            (publication_id, geography_version, level, code, year,
                             disaster_orders, flood_orders, drought_orders,
                             ground_movement_orders, last_disaster_year,
                             prevention_plans, flood_prevention_plans,
                             in_flood_atlas, flood_risk, ground_movement_risk,
                             earthquake_risk, wildfire_risk, industrial_risk,
                             nuclear_risk, dam_failure_risk)
                        select id, 'cog-2025', 'commune', '01053', 2026,
                               0, 0, 0, 0, null, 1, 1,
                               true, true, false, true, false, false, false, false
                        from pubs
                        where pubs.scope = 'risks'
                    )
                    insert into public.urban_zones
                        (publication_id, gid, plan, geography_version, level, commune_code,
                         label, description, zone_type, validated_on, geometry)
                    select id, 1, 'DU_01053', 'cog-2025', 'commune', '01053',
                           'UA', 'Centre urbain', 'U', date '2025-06-23',
                           extensions.st_geomfromtext(
                               'MULTIPOLYGON(((5.24 46.20, 5.25 46.20, 5.25 46.21, '
                               || '5.24 46.21, 5.24 46.20)))',
                               4326
                           )
                    from pubs
                    where pubs.scope = 'zoning'
                """)
                )
                await conn.commit()

            try:
                async with web_client() as http:
                    http.headers["Authorization"] = f"Bearer {token_factory()}"
                    transport = streamable_http_client(
                        "https://api.example.test/mcp", http_client=http
                    )
                    async with Client(transport) as client:
                        cases = [
                            (
                                "list_theme_indicators",
                                {"theme": "income", "filters": {"code": "01053"}},
                                "/v1/themes/income/indicators?code=01053",
                            ),
                            (
                                "compare_theme_territories",
                                {"theme": "energy", "selection": {"codes": ["69123", "01053"]}},
                                "/v1/themes/energy/comparison?codes=69123&codes=01053",
                            ),
                            (
                                "get_territory_profile",
                                {
                                    "level": "commune",
                                    "code": "01053",
                                    "themes": ["income", "risks", "energy"],
                                },
                                "/v1/territories/commune/01053/profile"
                                "?themes=income&themes=risks&themes=energy",
                            ),
                            (
                                "list_urban_planning_zones",
                                {"commune": "01053", "include_geometry": True, "limit": 5},
                                "/v1/urban-planning/zones?commune=01053"
                                "&include_geometry=true&limit=5",
                            ),
                        ]
                        for tool, args, path in cases:
                            mcp_res = await client.call_tool(tool, args)
                            http_res = await http.get(path)
                            assert http_res.status_code == 200
                            assert not mcp_res.is_error
                            assert mcp_res.structured_content == http_res.json()

                        # Verify semantic invariants directly on MCP structured output.
                        energy_comp = await client.call_tool(
                            "compare_theme_territories",
                            {"theme": "energy", "selection": {"codes": ["69123", "01053"]}},
                        )
                        assert energy_comp.structured_content is not None
                        assert [r["status"] for r in energy_comp.structured_content["items"]] == [
                            "available",
                            "low_count",
                        ]

                        profile = await client.call_tool(
                            "get_territory_profile",
                            {"level": "commune", "code": "01053", "themes": ["income", "risks"]},
                        )
                        assert profile.structured_content is not None
                        by_theme = {
                            t["theme"]: t["observations"][0]["values"]
                            for t in profile.structured_content["themes"]
                        }
                        assert by_theme["income"]["poverty_rate"] is None
                        assert by_theme["risks"]["disaster_orders"] == 0
                        assert by_theme["risks"]["wildfire_risk"] is False

                        zones = await client.call_tool(
                            "list_urban_planning_zones",
                            {"commune": "01053", "include_geometry": True, "limit": 5},
                        )
                        assert zones.structured_content is not None
                        assert zones.structured_content["items"][0]["geometry"] is not None
            finally:
                async with engine.begin() as cleanup:
                    await cleanup.execute(
                        text(
                            "delete from public.publications "
                            "where scope in ('income', 'energy', 'risks', 'zoning')"
                        )
                    )
                clear_years_cache()
        finally:
            await engine.dispose()

    asyncio.run(verify())


def test_mcp_rejects_invalid_inputs_with_tool_error() -> None:
    from mcp.server.mcpserver.exceptions import ToolError

    def unused_engine() -> AsyncEngine:
        raise RuntimeError("Should not connect to DB on invalid input")

    server = create_server(unused_engine)

    async def verify() -> None:
        for tool_name, arguments in (
            (
                "get_territory_profile",
                {"level": "commune", "code": "01053", "themes": ["income", "income"]},
            ),
            (
                "list_urban_planning_zones",
                {"commune": "01053", "label": ""},
            ),
            (
                "list_urban_planning_zones",
                {"commune": "01053", "include_geometry": True, "limit": 50},
            ),
        ):
            with pytest.raises(ToolError) as exc_info:
                await server.call_tool(tool_name, arguments)
            assert type(exc_info.value) is ToolError

    asyncio.run(verify())
