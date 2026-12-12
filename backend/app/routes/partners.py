from fastapi import APIRouter, HTTPException

from app.services.state import store

router = APIRouter(prefix="/partners", tags=["partners"])


@router.get("/{partner_id}/assessment")
def get_partner_assessment(partner_id: str) -> dict:
    """Return a partner's profile, Assessment, rank, and evidence trail."""
    if partner_id not in store.partners:
        raise HTTPException(
            status_code=404,
            detail=f"Partner '{partner_id}' not found.",
        )

    partner = store.partners[partner_id]
    assessment = store.assessments.get(partner_id)
    evidence_trail = store.get_evidence_for_partner(partner_id)
    rank = (
        store.ranking.index(partner_id) + 1
        if partner_id in store.ranking
        else None
    )

    return {
        "partner": partner.model_dump(),
        "assessment": assessment.model_dump() if assessment else None,
        "rank": rank,
        "evidence_trail": [ev.model_dump() for ev in evidence_trail],
    }


@router.get("/{partner_id}/downstream")
def get_partner_downstream(partner_id: str) -> dict:
    """Return dependents, propagated exposure, and upgrade-impact compatibility."""
    if partner_id not in store.partners:
        raise HTTPException(
            status_code=404,
            detail=f"Partner '{partner_id}' not found.",
        )

    assessment = store.assessments.get(partner_id)
    downstream = assessment.downstream if assessment else None
    dependents = downstream.dependents if downstream else []

    outgoing_edges = [e for e in store.edges if e.source_id == partner_id]
    dependent_details = [
        {
            "partner_id": dep_id,
            "name": store.partners[dep_id].name if dep_id in store.partners else dep_id,
            "tier": store.partners[dep_id].tier if dep_id in store.partners else None,
            "propagated_risk": (
                store.assessments[dep_id].downstream.propagated_risk
                if dep_id in store.assessments and store.assessments[dep_id].downstream
                else None
            ),
        }
        for dep_id in dependents
    ]

    return {
        "partner_id": partner_id,
        "own_risk": assessment.risk.get("central", 0.0) if assessment else 0.0,
        "propagated_risk": downstream.propagated_risk if downstream else 0.0,
        "critical_flow_count": len(outgoing_edges),
        "dependents": dependents,
        "dependent_details": dependent_details,
        "upgrade_impact": downstream.upgrade_impact if downstream else [],
        "mitigation_note": "Dual-stack or hybrid operation prevents compatibility breakage during transition.",
    }
