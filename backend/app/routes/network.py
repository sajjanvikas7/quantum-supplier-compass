from fastapi import APIRouter

from app.models.contracts import Assessment, Edge, Partner, ScenarioConfig
from app.services.state import store

router = APIRouter(tags=["network"])


@router.get("/network")
def get_network() -> dict:
    """Return partners, dependency edges, current assessments, ranking, and active scenario."""
    partners_list: list[Partner] = list(store.partners.values())
    edges_list: list[Edge] = store.edges
    assessments_map: dict[str, Assessment] = store.assessments
    scenario: ScenarioConfig = store.scenario

    return {
        "partners": [p.model_dump() for p in partners_list],
        "edges": [e.model_dump() for e in edges_list],
        "assessments": {
            pid: a.model_dump() for pid, a in assessments_map.items()
        },
        "ranking": store.ranking,
        "scenario": scenario.model_dump(),
        "using_mock_engine": False,
    }
