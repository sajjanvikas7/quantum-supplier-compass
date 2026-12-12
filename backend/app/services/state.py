from pathlib import Path

from app.services.data_loader import NetworkStore
from app.services.engine_adapter import assess_network_real

PERSON_B_DATA_PATH = Path("data/person_b/observed_network.json")
PERSON_A_DATA_PATH = Path("data/sample_network.json")
FALLBACK_DATA_PATH = Path("data/mock_network.json")

# Single shared in-memory store for the running API server
store = NetworkStore()


def recompute_all() -> None:
    """Recompute assessments and ranking for all partners using Person A's real engine."""
    assessments, ranking = assess_network_real(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=store.scenario,
        edge_lifetimes=store.edge_lifetimes,
    )
    store.assessments = assessments
    store.ranking = ranking


def initialize_store(data_path: Path | None = None) -> None:
    """Load initial network data and compute baseline assessments."""
    if data_path is not None:
        target = data_path
    elif PERSON_B_DATA_PATH.exists():
        target = PERSON_B_DATA_PATH
    elif PERSON_A_DATA_PATH.exists():
        target = PERSON_A_DATA_PATH
    else:
        target = FALLBACK_DATA_PATH

    store.load_from_json(target)
    recompute_all()
