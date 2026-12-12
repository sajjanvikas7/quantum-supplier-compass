from fastapi import APIRouter, Query

from app.services.engine_adapter import run_ask_next_real
from app.services.state import store

router = APIRouter(tags=["ask-next"])


@router.get("/ask-next")
def get_ask_next(
    k: int = Query(default=5, ge=1, le=50, description="Number of evidence requests to return"),
) -> dict:
    """Return ranked evidence requests by expected top-k uncertainty reduction per unit effort."""
    requests = run_ask_next_real(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=store.scenario,
        top=k,
        edge_lifetimes=store.edge_lifetimes,
    )
    return {
        "top_k": store.scenario.top_k,
        "limit": k,
        "requests": requests,
    }
