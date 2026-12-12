from fastapi import APIRouter, HTTPException

from app.models.contracts import ScenarioConfig
from app.services.engine_adapter import run_what_if_real
from app.services.state import recompute_all, store

router = APIRouter(tags=["scenario"])


@router.post("/scenario")
def update_scenario(config: ScenarioConfig) -> dict:
    """Recompute assessments under a new ScenarioConfig (timeline slider, assumptions, or mandate)."""
    previous_scenario = store.scenario
    store.scenario = config
    try:
        recompute_all()
    except ValueError as exc:
        store.scenario = previous_scenario
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    what_if_result = None
    if config.mandate is not None:
        deadline_years = max(0.5, float(config.mandate.year - 2026))
        what_if_result = run_what_if_real(
            partners=store.partners,
            evidence=store.evidence,
            edges=store.edges,
            scenario=store.scenario,
            mandate={
                "tiers": [config.mandate.tier],
                "deadline_years": deadline_years,
                "compliance": 0.8 if config.mandate.hybrid_required else 0.5,
            },
            edge_lifetimes=store.edge_lifetimes,
        )

    return {
        "scenario": store.scenario.model_dump(),
        "ranking": store.ranking,
        "assessments": {
            pid: a.model_dump() for pid, a in store.assessments.items()
        },
        "what_if": what_if_result,
    }
