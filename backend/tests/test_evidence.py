from fastapi.testclient import TestClient

from app.main import app


def test_submit_evidence_triggers_recomputation() -> None:
    with TestClient(app) as client:
        # Pick a partner and submit a new high-reliability attestation
        payload = {
            "id": "EV-TEST-001",
            "partner_id": "P-001",
            "type": "attestation",
            "source": "partner_portal",
            "reliability": 0.9,
            "observed_at": "2026-12-12T00:00:00Z",
            "observed_value": {"target": "sig", "value": "pqc", "age_years": 0.0},
            "notes": "Live portal attestation test",
        }
        res = client.post("/evidence", json=payload)
        assert res.status_code == 201

        data = res.json()
        assert data["status"] == "accepted"
        assert data["after"]["assessment"]["confidence"] >= data["before"]["assessment"]["confidence"]

        # Verify GET /partners/P-001/assessment reflects the new evidence item
        trail_res = client.get("/partners/P-001/assessment")
        assert trail_res.status_code == 200
        trail_ids = [ev["id"] for ev in trail_res.json()["evidence_trail"]]
        assert "EV-TEST-001" in trail_ids


def test_submit_evidence_rejects_duplicate_and_unknown_partner() -> None:
    with TestClient(app) as client:
        unknown_payload = {
            "id": "EV-UNKNOWN-1",
            "partner_id": "NO-SUCH-PARTNER",
            "type": "attestation",
            "source": "portal",
            "reliability": 0.8,
            "observed_at": "2026-12-12T00:00:00Z",
            "observed_value": {"target": "sig", "value": "pqc"},
        }
        assert client.post("/evidence", json=unknown_payload).status_code == 404

        dup_payload = {
            "id": "EV-DUP-1",
            "partner_id": "P-002",
            "type": "questionnaire",
            "source": "portal",
            "reliability": 0.6,
            "observed_at": "2026-12-12T00:00:00Z",
            "observed_value": {"target": "kem", "value": "migrating"},
        }
        assert client.post("/evidence", json=dup_payload).status_code == 201
        assert client.post("/evidence", json=dup_payload).status_code == 409


def test_submit_evidence_rejects_invalid_reliability() -> None:
    with TestClient(app) as client:
        bad_payload = {
            "id": "EV-BAD-REL",
            "partner_id": "P-001",
            "type": "attestation",
            "source": "portal",
            "reliability": 1.8,  # invalid > 1.0
            "observed_at": "2026-12-12T00:00:00Z",
            "observed_value": {"target": "sig", "value": "pqc"},
        }
        assert client.post("/evidence", json=bad_payload).status_code == 422
