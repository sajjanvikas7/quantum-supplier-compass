from fastapi.testclient import TestClient

from app.main import app


def test_post_scenario_slider_and_mandate() -> None:
    with TestClient(app) as client:
        # Pessimistic timeline + Tier-1 mandate
        payload = {
            "quantum_years_distribution": "pessimistic",
            "mandate": {"tier": 1, "year": 2030, "hybrid_required": True},
            "tau": 2.0,
            "top_k": 5,
        }
        res = client.post("/scenario", json=payload)
        assert res.status_code == 200

        data = res.json()
        assert data["scenario"]["quantum_years_distribution"] == "pessimistic"
        assert len(data["ranking"]) == 50
        assert data["what_if"] is not None
        assert "residual_exposure_share" in data["what_if"]
        assert "breaks" in data["what_if"]


def test_post_scenario_rejects_invalid_custom_z() -> None:
    with TestClient(app) as client:
        bad_payload = {
            "quantum_years_distribution": {"min": 20, "mode": 10, "max": 5},  # invalid min > max
            "tau": 2.0,
            "top_k": 5,
        }
        assert client.post("/scenario", json=bad_payload).status_code == 422


def test_get_benchmark_returns_person_b_cached_results() -> None:
    with TestClient(app) as client:
        res = client.get("/benchmark")
        assert res.status_code == 200
        data = res.json()
        assert data["source"] == "person_b_cached_outputs"
        assert "results_by_mismatch" in data["benchmark"]
        assert "selected_tau" in data["calibration"]
        assert "curve" in data["coverage_analysis"]
        assert data["cached_scan_summary"]["count"] == 100


def test_get_sensitivity_and_assumptions() -> None:
    with TestClient(app) as client:
        sens_res = client.get("/sensitivity?n=10")
        assert sens_res.status_code == 200
        sens = sens_res.json()
        assert "stability" in sens
        assert "top_k_overlap" in sens
        assert 0.0 <= sens["top_k_overlap"] <= 1.0

        assump_res = client.get("/assumptions")
        assert assump_res.status_code == 200
        assump = assump_res.json()
        assert "priors_by_tier" in assump
        assert "likelihoods" in assump
        assert "tau" in assump
