"""Integration tests for authentication endpoints."""
from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from jose import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import User


pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------


async def test_register_happy_path(client: AsyncClient) -> None:
    """Registering with a unique email and username returns 201 and user data."""
    response = await client.post(
        "/auth/register",
        json={
            "email": "newuser@example.com",
            "username": "newuser",
            "password": "securepass1",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "newuser@example.com"
    assert data["username"] == "newuser"
    assert "id" in data
    assert "password" not in data
    assert "password_hash" not in data


async def test_register_duplicate_email(client: AsyncClient) -> None:
    """Registering with an already-used email returns 409."""
    payload = {
        "email": "dup@example.com",
        "username": "firstuser",
        "password": "securepass1",
    }
    r1 = await client.post("/auth/register", json=payload)
    assert r1.status_code == 201

    payload["username"] = "seconduser"
    r2 = await client.post("/auth/register", json=payload)
    assert r2.status_code == 409
    assert "email" in r2.json()["detail"].lower()


async def test_register_duplicate_username(client: AsyncClient) -> None:
    """Registering with an already-used username returns 409."""
    r1 = await client.post(
        "/auth/register",
        json={"email": "a@example.com", "username": "taken", "password": "securepass1"},
    )
    assert r1.status_code == 201

    r2 = await client.post(
        "/auth/register",
        json={"email": "b@example.com", "username": "taken", "password": "securepass1"},
    )
    assert r2.status_code == 409


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


async def test_login_happy_path(client: AsyncClient) -> None:
    """Logging in with correct credentials returns a JWT token."""
    await client.post(
        "/auth/register",
        json={"email": "login@example.com", "username": "loginuser", "password": "mypassword1"},
    )
    response = await client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": "mypassword1"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    # Token should decode correctly
    payload = jwt.decode(
        data["access_token"],
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    assert "sub" in payload


async def test_login_wrong_password(client: AsyncClient) -> None:
    """Logging in with a wrong password returns 401."""
    await client.post(
        "/auth/register",
        json={"email": "wp@example.com", "username": "wpuser", "password": "rightpass1"},
    )
    response = await client.post(
        "/auth/login",
        json={"email": "wp@example.com", "password": "wrongpass"},
    )
    assert response.status_code == 401


async def test_login_unknown_email(client: AsyncClient) -> None:
    """Logging in with an unknown email returns 401."""
    response = await client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "doesnotmatter"},
    )
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# Protected endpoint
# ---------------------------------------------------------------------------


async def test_protected_endpoint_no_token(client: AsyncClient) -> None:
    """Accessing a protected endpoint without a token returns 401."""
    response = await client.get("/list")
    assert response.status_code == 401


async def test_protected_endpoint_with_valid_token(
    client: AsyncClient,
    test_user: tuple[User, str],
) -> None:
    """Accessing a protected endpoint with a valid token succeeds."""
    _, token = test_user
    response = await client.get("/list", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


async def test_protected_endpoint_expired_token(client: AsyncClient) -> None:
    """Accessing a protected endpoint with an expired token returns 401."""
    # Build an already-expired token
    payload = {
        "sub": "999",
        "exp": datetime.now(tz=timezone.utc) - timedelta(seconds=1),
        "iat": datetime.now(tz=timezone.utc) - timedelta(days=8),
    }
    expired_token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    response = await client.get(
        "/list",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert response.status_code == 401


async def test_protected_endpoint_malformed_token(client: AsyncClient) -> None:
    """Accessing a protected endpoint with a garbage token returns 401."""
    response = await client.get(
        "/list",
        headers={"Authorization": "Bearer this.is.garbage"},
    )
    assert response.status_code == 401
