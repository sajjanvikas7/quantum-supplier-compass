from fastapi.testclient import TestClient

from app.main import app


def test_get_partner_assessment_valid() -> None:
    with TestClient(app) as client:
        response = client.get("/partners/P-001/assessment")
        assert response.status_code == 200

        data = response.json()
        assert data["partner"]["id"] == "P-001"
        assert data["assessment"]["partner_id"] == "P-001"
        assert "missing_evidence" in data["assessment"]
        assert "explanation" in data["assessment"]
        assert isinstance(data["evidence_trail"], list)
        assert isinstance(data["rank"], int)
        assert data["rank"] >= 1


def test_get_partner_assessment_not_found() -> None:
    with TestClient(app) as client:
        response = client.get("/partners/INVALID-999/assessment")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
