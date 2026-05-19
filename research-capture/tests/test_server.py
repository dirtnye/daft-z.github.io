import pytest
from httpx import AsyncClient, ASGITransport
from datetime import datetime, timezone


@pytest.fixture
async def client(tmp_db, monkeypatch):
    import research_capture.server.app as app_module
    monkeypatch.setattr(app_module, "_db_path", tmp_db)
    from research_capture.server.app import app
    from research_capture.server.db import init_db
    await init_db(tmp_db)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


async def test_create_visit(client):
    payload = {"url": "https://example.com", "title": "Example", "text": "hello world"}
    resp = await client.post("/visits", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["url"] == "https://example.com"
    assert data["id"] > 0


async def test_deduplication(client):
    payload = {
        "url": "https://example.com/page",
        "title": "Page",
        "text": "content",
        "visited_at": "2025-05-19T10:00:00",
    }
    r1 = await client.post("/visits", json=payload)
    r2 = await client.post("/visits", json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 201
    # Both return the same record (deduped)
    assert r1.json()["id"] == r2.json()["id"]


async def test_list_since_minutes(client):
    payload = {"url": "https://docs.python.org", "title": "Python Docs", "text": "content"}
    await client.post("/visits", json=payload)
    resp = await client.get("/visits", params={"since_minutes": 60})
    assert resp.status_code == 200
    visits = resp.json()
    assert len(visits) >= 1
    assert any(v["url"] == "https://docs.python.org" for v in visits)
