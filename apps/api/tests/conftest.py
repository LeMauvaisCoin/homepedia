from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from homepedia_api.db import get_connection
from homepedia_api.main import create_app
from homepedia_api.settings import Settings


@pytest.fixture
def offline_client() -> TestClient:
    """Client without a database: the lifespan is not started, the connection is overridden."""
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: None
    return TestClient(app)


@pytest.fixture
def database_client() -> Iterator[TestClient]:
    with TestClient(create_app()) as client:
        yield client


@pytest.fixture
def session_headers() -> Iterator[Callable[..., dict[str, str]]]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    settings = Settings(
        _env_file=None,
        database_url="postgresql://test:test@localhost/test",
        clerk_jwt_key=public_key.decode(),
        clerk_issuer="https://homepedia-test.clerk.accounts.dev",
        clerk_authorized_parties=["https://homepedia.test"],
    )

    def encode(subject: str = "user_test", **overrides: object) -> dict[str, str]:
        now = datetime.now(UTC)
        claims = {
            "iss": "https://homepedia-test.clerk.accounts.dev",
            "azp": "https://homepedia.test",
            "sub": subject,
            "sid": "sess_test",
            "exp": now + timedelta(minutes=1),
            "nbf": now - timedelta(seconds=1),
            **overrides,
        }
        token = jwt.encode(claims, key, algorithm="RS256")
        return {"Authorization": f"Bearer {token}"}

    with patch("homepedia_api.auth.get_settings", return_value=settings):
        yield encode
