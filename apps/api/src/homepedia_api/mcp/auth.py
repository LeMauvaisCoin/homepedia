import asyncio
from typing import Self

import jwt
from mcp.server.auth.provider import AccessToken
from pydantic import AnyHttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class MCPSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="MCP_", extra="ignore", hide_input_in_errors=True
    )

    resource_url: AnyHttpUrl | None = None
    issuer_url: str | None = None
    jwks_url: AnyHttpUrl | None = None

    @model_validator(mode="after")
    def validate_urls(self) -> Self:
        issuer = AnyHttpUrl(self.issuer_url) if self.issuer_url else None
        urls = (self.resource_url, issuer, self.jwks_url)
        if all(url is None for url in urls):
            return self
        if any(url is None for url in urls):
            raise ValueError("Set MCP_RESOURCE_URL, MCP_ISSUER_URL and MCP_JWKS_URL together.")
        for url in urls:
            if url is not None and (
                (url.scheme != "https" and url.host not in {"127.0.0.1", "localhost", "[::1]"})
                or url.username
                or url.password
                or url.fragment is not None
                or url.query is not None
            ):
                raise ValueError(
                    "MCP URLs must use HTTPS or loopback HTTP without URL credentials."
                )
        if self.resource_url is not None and self.resource_url.path != "/mcp":
            raise ValueError("MCP_RESOURCE_URL must end in /mcp.")
        return self


class JWTVerifier:
    def __init__(self, *, issuer: str, resource: str, jwks_url: str) -> None:
        self.issuer = issuer
        self.resource = resource
        self.keys = jwt.PyJWKClient(jwks_url, timeout=5)

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            return await asyncio.to_thread(self._verify, token)
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
            return None

    def _verify(self, token: str) -> AccessToken | None:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
            return None
        key = self.keys.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=self.issuer,
            audience=self.resource,
            options={"require": ["iss", "aud", "exp", "sub"]},
        )
        scope = claims.get("scope", "")
        client_id = claims.get("client_id", claims["sub"])
        if not isinstance(scope, str) or not isinstance(client_id, str):
            return None
        return AccessToken(
            token=token,
            client_id=client_id,
            subject=claims["sub"],
            scopes=scope.split(),
            expires_at=int(claims["exp"]),
            resource=self.resource,
        )
