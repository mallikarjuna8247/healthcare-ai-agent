"""Authentication tests."""

import pytest
from httpx import AsyncClient, ASGITransport
from uuid import uuid4

from app.main import app


@pytest.mark.asyncio
async def test_register_user():
    """Test user registration."""
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"test_{uuid4().hex[:8]}@example.com",
                "password": "securepassword123",
                "full_name": "Test User",
                "role": "patient",
            },
        )
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["email"].startswith("test_")
    assert data["role"] == "patient"


@pytest.mark.asyncio
async def test_login_user():
    """Test user login."""
    email = f"test_{uuid4().hex[:8]}@example.com"
    password = "securepassword123"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        # Register first
        await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "role": "patient"},
        )

        # Login
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_invalid_login():
    """Test login with invalid credentials."""
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/auth/login",
            json={"email": "nonexistent@example.com", "password": "wrongpassword"},
        )
    assert response.status_code == 401