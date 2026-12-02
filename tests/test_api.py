import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from src.api.main import app
from src.storage import engine, orders


@pytest.fixture
def client(db):
    with TestClient(app) as client:
        yield client


def headers(client, role="viewer"):
    token = client.post("/auth/token", json={"username": role, "password": "pressline-demo"}).json()
    return {"Authorization": f"Bearer {token['access_token']}"}


@pytest.mark.parametrize(
    "path",
    [
        "/lines",
        "/lines/L1/oee",
        "/downtime/pareto",
        "/scrap/pareto",
        "/dies",
        "/dies/D100/history",
        "/work-orders",
        "/data-quality",
    ],
)
def test_read_requires_auth(client, path):
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers(client)).status_code == 200


@pytest.mark.parametrize("role", ["viewer", "maintenance", "admin"])
def test_login_roles(client, role):
    assert client.get("/lines", headers=headers(client, role)).status_code == 200


@pytest.mark.parametrize(
    "username,password",
    [("viewer", "bad"), ("evil", "pressline-demo"), ("admin", ""), ("VIEWER", "pressline-demo")],
)
def test_bad_login(client, username, password):
    assert (
        client.post("/auth/token", json={"username": username, "password": password}).status_code
        == 401
    )


def test_viewer_cannot_approve(client):
    with engine().begin() as conn:
        conn.execute(insert(orders).values(id=1, die_id="D100", trigger_key="test", status="OPEN"))
    assert client.post("/work-orders/1/approve", headers=headers(client)).status_code == 403
    assert (
        client.post("/work-orders/1/approve", headers=headers(client, "maintenance")).status_code
        == 200
    )
    assert (
        client.post("/work-orders/1/approve", headers=headers(client, "maintenance")).status_code
        == 409
    )


def test_invalid_jwt(client):
    assert client.get("/lines", headers={"Authorization": "Bearer forged"}).status_code == 401


def test_missing_entities(client):
    auth = headers(client, "admin")
    assert client.get("/lines/ALIEN/oee", headers=auth).status_code == 404
    assert client.get("/dies/ALIEN/history", headers=auth).status_code == 404
    assert client.post("/work-orders/999/approve", headers=auth).status_code == 404


def test_assistant_empty_is_grounded(client):
    result = client.post("/assistant", headers=headers(client), json={"question": "Lowest OEE?"})
    assert result.status_code == 200
    assert result.json()["tools"][0]["result"] == {"message": "No processed data available"}


def test_invalid_date_range(client):
    assert (
        client.get(
            "/lines/L1/oee?from=2026-12-01&to=2026-11-01", headers=headers(client)
        ).status_code
        == 422
    )
