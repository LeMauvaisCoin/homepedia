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

from homepedia_api.main import create_configured_app
from homepedia_api.mcp.server import READ_SCOPE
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
                    "compare_theme_communes",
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
                        "compare_theme_communes",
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

                invalid = await client.call_tool("list_territories", {"limit": 101})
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

    asyncio.run(verify())
