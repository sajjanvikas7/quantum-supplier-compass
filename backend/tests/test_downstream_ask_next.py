from fastapi.testclient import TestClient

from app.main import app


def test_get_partner_downstream_valid_and_not_found() -> None:
    with TestClient(app) as client:
        res = client.get("/partners/P-001/downstream")
        assert res.status_code == 200
        data = res.json()
        assert data["partner_id"] == "P-001"
        assert "propagated_risk" in data
        assert isinstance(data["dependents"], list)
        assert isinstance(data["upgrade_impact"], list)
        assert data["critical_flow_count"] >= 0

        res_missing = client.get("/partners/NO-SUCH-ID/downstream")
        assert res_missing.status_code == 404


def test_get_ask_next_valid_and_invalid_k() -> None:
    with TestClient(app) as client:
        res = client.get("/ask-next?k=7")
        assert res.status_code == 200
        data = res.json()
        assert data["limit"] == 7
        assert len(data["requests"]) == 7
        first = data["requests"][0]
        assert "partner_id" in first
        assert "evidence_type" in first
        assert "uncertainty_reduction" in first
        assert "effort" in first

        # Default k=5
        res_default = client.get("/ask-next")
        assert res_default.status_code == 200
        assert len(res_default.json()["requests"]) == 5

        # Invalid k=-1 should fail validation with 422
        assert client.get("/ask-next?k=-1").status_code == 422
