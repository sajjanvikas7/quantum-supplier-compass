from fastapi.testclient import TestClient

from app.main import app


def test_get_network_returns_partners_edges_and_assessments() -> None:
    with TestClient(app) as client:
        response = client.get("/network")
        assert response.status_code == 200

        data = response.json()
        assert data["using_mock_engine"] is False
        assert len(data["partners"]) == 50
        assert len(data["edges"]) > 0
        assert len(data["ranking"]) == 50
        assert "P-001" in data["assessments"]

        p001_assessment = data["assessments"]["P-001"]
        assert "risk" in p001_assessment
        assert "confidence" in p001_assessment
        assert "signatures" in p001_assessment["probs"]
        assert "key_exchange" in p001_assessment["probs"]
        assert 0.0 <= p001_assessment["confidence"] <= 1.0


def test_get_network_cors_headers() -> None:
    with TestClient(app) as client:
        response = client.get(
            "/network",
            headers={"Origin": "http://localhost:5173"},
        )
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
