from fastapi.testclient import TestClient

from app.main import app


def test_cors_preflight_for_post_endpoints() -> None:
    """Browsers send OPTIONS preflight before POST /evidence and POST /scenario."""
    with TestClient(app) as client:
        for path in ("/evidence", "/scenario"):
            res = client.options(
                path,
                headers={
                    "Origin": "http://localhost:3000",
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                },
            )
            assert res.status_code == 200
            assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_person_d_submit_attestation_payload() -> None:
    """Matches exact payload sent by Person D's submitAttestationToApi() in src/lib/api.ts."""
    with TestClient(app) as client:
        payload = {
            "id": "ev-P-001-frontend-test",
            "partner_id": "P-001",
            "type": "attestation",
            "source": "partner_portal",
            "reliability": 0.85,
            "observed_at": "2026-12-12T01:20:00.000Z",
            "observed_value": {"status": "pqc"},
            "notes": "Submitted from React UI",
        }
        res = client.post("/evidence", json=payload)
        assert res.status_code == 201
        data = res.json()
        assert data["after"]["assessment"]["confidence"] >= data["before"]["assessment"]["confidence"]


def test_full_nine_step_demo_flow_end_to_end() -> None:
    """Walks through all 9 steps of the demo script (PDF Section 12.1) against live FastAPI."""
    with TestClient(app) as client:
        # 1. Health check (fetchBackendHealth)
        assert client.get("/health").json()["status"] == "ok"

        # 2. Load 50-partner network map
        net = client.get("/network").json()
        assert len(net["partners"]) == 50
        top_partner_id = net["ranking"][0]

        # 3. Open partner card: evidence trail & missing evidence
        card = client.get(f"/partners/{top_partner_id}/assessment").json()
        assert "missing_evidence" in card["assessment"]
        assert "explanation" in card["assessment"]

        # 4. Ask next: get top evidence request
        ask = client.get("/ask-next?k=5").json()
        assert len(ask["requests"]) == 5
        suggested = ask["requests"][0]

        # 5. Submit that suggested evidence live and verify confidence shift
        ev_res = client.post(
            "/evidence",
            json={
                "id": "ev-demo-step-5",
                "partner_id": suggested["partner_id"],
                "type": suggested["evidence_type"]
                if suggested["evidence_type"] in ("tls_scan", "attestation", "questionnaire", "contract")
                else "attestation",
                "source": "partner_portal",
                "reliability": 0.85,
                "observed_at": "2026-12-12T01:25:00Z",
                "observed_value": {"target": suggested["target"], "value": "pqc"},
            },
        )
        assert ev_res.status_code == 201
        ev_body = ev_res.json()
        assert ev_body["after"]["assessment"]["confidence"] >= ev_body["before"]["assessment"]["confidence"]

        # 6. Move quantum timeline slider + simulate what-if mandate
        scen_res = client.post(
            "/scenario",
            json={
                "quantum_years_distribution": "pessimistic",
                "mandate": {"tier": 1, "year": 2030, "hybrid_required": True},
                "tau": 2.0,
                "top_k": 5,
            },
        )
        assert scen_res.status_code == 200
        assert scen_res.json()["what_if"] is not None

        # 7. Downstream dependents & upgrade impact
        down = client.get(f"/partners/{top_partner_id}/downstream").json()
        assert "propagated_risk" in down
        assert "upgrade_impact" in down

        # 8. Assumptions & sensitivity
        assert client.get("/assumptions").status_code == 200
        assert client.get("/sensitivity?n=10").status_code == 200

        # 9. Closing benchmark chart
        bench = client.get("/benchmark").json()
        assert "results_by_mismatch" in bench["benchmark"]
        assert "curve" in bench["coverage_analysis"]
