import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from app.services.engine_adapter import get_assumptions_real, run_sensitivity_real
from app.services.state import store

router = APIRouter(tags=["benchmark-and-sensitivity"])

_PERSON_B_DIR = Path("data/person_b")


def _load_json_if_exists(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/benchmark")
def get_benchmark() -> dict:
    """Return Person B's cached non-circular benchmark, calibration, and coverage curve."""
    benchmark = _load_json_if_exists(_PERSON_B_DIR / "benchmark_results.json")
    calibration = _load_json_if_exists(_PERSON_B_DIR / "calibration_results.json")
    coverage = _load_json_if_exists(_PERSON_B_DIR / "coverage_analysis.json")
    scans = _load_json_if_exists(_PERSON_B_DIR / "cached_tls_scans.json")

    if benchmark is None:
        raise HTTPException(
            status_code=404,
            detail="Cached benchmark_results.json not found in data/person_b/.",
        )

    return {
        "source": "person_b_cached_outputs",
        "benchmark": benchmark,
        "calibration": calibration,
        "coverage_analysis": coverage,
        "cached_scan_summary": (
            {
                "cache_type": scans.get("cache_type"),
                "count": scans.get("count"),
                "openssl_3_5_plus_detected": scans.get("openssl_3_5_plus_detected"),
                "note": scans.get("note"),
            }
            if scans
            else None
        ),
    }


@router.get("/sensitivity")
def get_sensitivity(
    n: int = Query(default=30, ge=5, le=200, description="Number of perturbation runs"),
) -> dict:
    """Return top-k rank stability under +/-30% perturbed priors and reliability weights."""
    return run_sensitivity_real(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=store.scenario,
        n=n,
        edge_lifetimes=store.edge_lifetimes,
    )


@router.get("/assumptions")
def get_assumptions() -> dict:
    """Return all editable model assumptions (priors, likelihood tables, weights, tau, scenario)."""
    return get_assumptions_real(store.scenario)
