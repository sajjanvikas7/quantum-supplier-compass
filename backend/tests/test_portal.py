from fastapi.testclient import TestClient

from app.main import app


def test_hub_page_loads() -> None:
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Quantum-Readiness Network Map (Backend Hub)" in response.text


def test_portal_page_loads() -> None:
    with TestClient(app) as client:
        response = client.get("/portal")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Supplier PQC Attestation Portal" in response.text
        assert "/evidence" in response.text
