
import numpy as np
from fastapi import FastAPI

from engine import Config, run
from engine.synth import make_world
from engine.service import result_to_dict
from fastapi import HTTPException
from engine.loader import _build

app = FastAPI(
    title="WeakLink API",
    description="Quantum-readiness assessment for supplier networks",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "WeakLink API is running!",
        "status": "success"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/demo/assessment")
def demo_assessment():
    # Generate sample supplier data
    rng = np.random.default_rng(42)
    net, truth, evidence = make_world(rng, n=10)

    # Run the quantum-readiness assessment
    cfg = Config()
    result = run(net, evidence, cfg)

    # Convert results into JSON
    return {
        "data_type": "synthetic_demo",
        "supplier_count": len(net),
        "assessment": result_to_dict(result, cfg)
    }

@app.post("/assess")
def assess_suppliers(payload: dict):
    try:
        # Convert incoming JSON into engine objects
        net, evidence = _build(
            payload.get("partners", []),
            [
                dict(flow, partner_id=partner["id"])
                for partner in payload.get("partners", [])
                for flow in partner.get("flows", [])
            ],
            payload.get("evidence", [])
        )

        # Run the actual assessment
        cfg = Config()
        result = run(net, evidence, cfg)

        # Return JSON results
        return {
            "data_type": "submitted_supplier_data",
            "supplier_count": len(net),
            "assessment": result_to_dict(result, cfg)
        }

    except (ValueError, KeyError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error))
