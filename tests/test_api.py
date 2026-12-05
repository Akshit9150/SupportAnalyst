from fastapi.testclient import TestClient

from backend.main import app


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_query():
    with TestClient(app) as client:
        response = client.post("/query", json={"question": "How many tickets are currently open?"})
        assert response.status_code == 200
        assert "answer" in response.json()
