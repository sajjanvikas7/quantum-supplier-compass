"""TEMPORARY MOCK ENGINE INTERFACE.

This file is a placeholder for Person A's mathematical engine.
All probabilities, confidence scores, risk numbers, and Ask-Next rankings
returned here are deterministic mock placeholders for integration testing only.
They will be replaced by Person A's real engine in Phase 5 and Phase 9.
"""

from app.models.contracts import (
    Assessment,
    DownstreamInfo,
    Edge,
    EvidenceItem,
    Partner,
    ReadinessProbs,
    ScenarioConfig,
)


def assess_partner_mock(
    partner: Partner,
    evidence_items: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
) -> Assessment:
    """Return a valid mock Assessment for one partner (PLACEHOLDER ONLY)."""
    dependents = sorted({e.target_id for e in edges if e.source_id == partner.id})

    has_attestation = any(e.type == "attestation" for e in evidence_items)
    has_questionnaire = any(e.type == "questionnaire" for e in evidence_items)
    has_tls = any(e.type == "tls_scan" for e in evidence_items)

    # Simple placeholder logic so adding evidence visibly shifts mock confidence/action
    if has_attestation:
        sig_probs = ReadinessProbs(vulnerable=0.20, transitioning=0.50, ready=0.30)
        kex_probs = ReadinessProbs(vulnerable=0.10, transitioning=0.30, ready=0.60)
        confidence = 0.78
        missing = ["pki_roadmap"]
        action = "require_hybrid_pqc"
    elif has_questionnaire:
        sig_probs = ReadinessProbs(vulnerable=0.55, transitioning=0.30, ready=0.15)
        kex_probs = ReadinessProbs(vulnerable=0.45, transitioning=0.35, ready=0.20)
        confidence = 0.52
        missing = ["pki_roadmap", "signed_attestation"]
        action = "request_attestation"
    elif has_tls:
        sig_probs = ReadinessProbs(vulnerable=0.58, transitioning=0.30, ready=0.12)
        kex_probs = ReadinessProbs(vulnerable=0.50, transitioning=0.35, ready=0.15)
        confidence = 0.34
        missing = ["document_signing_algorithm", "pki_roadmap"]
        action = "request_attestation"
    else:
        sig_probs = ReadinessProbs(vulnerable=0.60, transitioning=0.30, ready=0.10)
        kex_probs = ReadinessProbs(vulnerable=0.60, transitioning=0.30, ready=0.10)
        confidence = 0.15
        missing = ["tls_scan", "document_signing_algorithm", "pki_roadmap"]
        action = "request_attestation"

    # Placeholder scenario scaling
    scenario_multiplier = 1.0
    if scenario.quantum_years_distribution == "pessimistic":
        scenario_multiplier = 1.15
    elif scenario.quantum_years_distribution == "optimistic":
        scenario_multiplier = 0.80

    base_risk = round(min(1.0, partner.criticality * 0.8 * scenario_multiplier), 2)
    pessimistic_risk = round(min(1.0, base_risk * 1.2), 2)

    explanation = [
        "[MOCK ENGINE] Placeholder assessment until Person A's engine is integrated.",
        f"Partner holds records with {partner.record_lifetime_years:.0f}-year lifetime; "
        f"estimated migration time {partner.migration_time_years:.1f} years.",
        f"Evidence items observed: {len(evidence_items)}.",
    ]

    return Assessment(
        partner_id=partner.id,
        probs={"signatures": sig_probs, "key_exchange": kex_probs},
        confidence=confidence,
        downstream=DownstreamInfo(
            dependents=dependents,
            propagated_risk=round(min(1.0, base_risk * 0.9), 2),
            upgrade_impact=[
                {
                    "counterparty_id": dep_id,
                    "status": "unknown",
                    "mitigation": "dual_stack_or_hybrid",
                }
                for dep_id in dependents
            ],
        ),
        risk={"central": base_risk, "pessimistic": pessimistic_risk},
        missing_evidence=missing,
        explanation=explanation,
        recommended_action=action,
    )


def assess_network_mock(
    partners: dict[str, Partner],
    evidence: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
) -> dict[str, Assessment]:
    """Assess all partners using the temporary mock engine."""
    results: dict[str, Assessment] = {}
    for partner_id, partner in partners.items():
        partner_evidence = [e for e in evidence if e.partner_id == partner_id]
        results[partner_id] = assess_partner_mock(
            partner=partner,
            evidence_items=partner_evidence,
            edges=edges,
            scenario=scenario,
        )
    return results
