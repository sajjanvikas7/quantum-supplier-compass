import pytest
from pydantic import ValidationError

from app.models.contracts import (
    Assessment,
    Edge,
    EvidenceItem,
    Partner,
    ScenarioConfig,
)


def test_partner_valid_and_invalid() -> None:
    p = Partner(
        id="P-017",
        name="Acme Pharma",
        tier=1,
        sector="pharma",
        record_types=["quality_record"],
        record_lifetime_years=30,
        criticality=0.9,
        migration_time_years=4.0,
    )
    assert p.id == "P-017"

    with pytest.raises(ValidationError):
        Partner(
            id="P-BAD",
            name="Bad Tier",
            tier=5,  # invalid: must be 1-3
            sector="pharma",
            record_types=[],
            record_lifetime_years=10,
            criticality=0.5,
            migration_time_years=2,
        )


def test_edge_valid_and_invalid() -> None:
    e = Edge(
        source_id="P-017",
        target_id="P-001",
        flow_type="quality_record",
        volume_weight=0.8,
        data_criticality=0.9,
    )
    assert e.flow_type == "quality_record"

    with pytest.raises(ValidationError):
        Edge(
            source_id="P-017",
            target_id="P-001",
            flow_type="unknown_flow",  # invalid literal
            volume_weight=0.8,
            data_criticality=0.9,
        )


def test_evidence_item_valid_and_invalid() -> None:
    ev = EvidenceItem(
        id="EV-001",
        partner_id="P-017",
        type="tls_scan",
        source="public_scanner",
        reliability=0.25,
        observed_at="2026-12-12T00:00:00Z",
        observed_value={"tls_version": "1.3", "hybrid_kex": False},
        notes="maturity signal, not proof of signing or PKI posture",
    )
    assert ev.reliability == 0.25

    with pytest.raises(ValidationError):
        EvidenceItem(
            id="EV-BAD",
            partner_id="P-017",
            type="tls_scan",
            source="public_scanner",
            reliability=1.5,  # invalid: > 1.0
            observed_at="2026-12-12T00:00:00Z",
            observed_value={},
        )


def test_assessment_example_from_pdf() -> None:
    a = Assessment(
        partner_id="P-017",
        probs={"vulnerable": 0.58, "transitioning": 0.30, "ready": 0.12},
        confidence=0.34,
        risk={"central": 0.71, "pessimistic": 0.88},
        missing_evidence=["document_signing_algorithm", "pki_roadmap"],
        explanation=[
            "Public site uses RSA-2048 with no hybrid key exchange (weak signal).",
            "Holds 30-year batch records; migration expected to take 4+ years.",
            "We have no evidence about how documents are signed.",
        ],
        recommended_action="request_attestation",
    )
    assert a.partner_id == "P-017"
    assert a.confidence == 0.34


def test_scenario_config_defaults() -> None:
    cfg = ScenarioConfig()
    assert cfg.quantum_years_distribution == "central"
    assert cfg.tau == 2.0
    assert cfg.top_k == 5
