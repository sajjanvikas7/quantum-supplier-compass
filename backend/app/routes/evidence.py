from fastapi import APIRouter, HTTPException

from app.models.contracts import EvidenceItem
from app.services.state import recompute_all, store

router = APIRouter(tags=["evidence"])


@router.post("/evidence", status_code=201)
def submit_evidence(item: EvidenceItem) -> dict:
    """Submit a new EvidenceItem, store it, and trigger assessment recomputation."""
    if item.partner_id not in store.partners:
        raise HTTPException(
            status_code=404,
            detail=f"Partner '{item.partner_id}' not found.",
        )

    before_assessment = store.assessments.get(item.partner_id)
    before_rank = (
        store.ranking.index(item.partner_id) + 1
        if item.partner_id in store.ranking
        else None
    )

    try:
        store.add_evidence(item)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    recompute_all()

    after_assessment = store.assessments.get(item.partner_id)
    after_rank = (
        store.ranking.index(item.partner_id) + 1
        if item.partner_id in store.ranking
        else None
    )

    return {
        "status": "accepted",
        "evidence": item.model_dump(),
        "before": {
            "assessment": before_assessment.model_dump() if before_assessment else None,
            "rank": before_rank,
        },
        "after": {
            "assessment": after_assessment.model_dump() if after_assessment else None,
            "rank": after_rank,
        },
        "ranking": store.ranking,
    }
