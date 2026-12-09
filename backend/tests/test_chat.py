"""Chat endpoint tests."""

import pytest
from httpx import AsyncClient, ASGITransport
from uuid import uuid4

from app.main import app


@pytest.mark.asyncio
async def test_chat_non_streaming():
    """Test non-streaming chat endpoint."""
    email = f"test_{uuid4().hex[:8]}@example.com"
    password = "securepassword123"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        # Register and login
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        login_resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        token = login_resp.json()["access_token"]

        # Chat
        headers = {"Authorization": f"Bearer {token}"}
        response = await client.post(
            "/api/v1/chat",
            json={"message": "Hello, I have a question about diabetes", "stream": False},
            headers=headers,
        )

    assert response.status_code == 200
    data = response.json()
    assert "conversation_id" in data
    assert "message_id" in data
    assert "content" in data
    assert data["role"] == "assistant"


@pytest.mark.asyncio
async def test_chat_streaming():
    """Test streaming chat endpoint."""
    email = f"test_{uuid4().hex[:8]}@example.com"
    password = "securepassword123"

    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        await client.post("/api/v1/auth/register", json={"email": email, "password": password})
        login_resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        token = login_resp.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}
        response = await client.post(
            "/api/v1/chat/stream",
            json={"message": "Hello", "stream": True},
            headers=headers,
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"

    # Check SSE format
    content = response.text
    assert "data:" in content
    assert "type" in content


@pytest.mark.asyncio
async def test_anonymous_chat():
    """Test anonymous chat endpoint."""
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/chat/stream/anonymous",
            json={"message": "Hello, anonymous"},
        )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/event-stream; charset=utf-8"