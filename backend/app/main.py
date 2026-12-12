from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.ask_next import router as ask_next_router
from app.routes.benchmark import router as benchmark_router
from app.routes.evidence import router as evidence_router
from app.routes.network import router as network_router
from app.routes.partners import router as partners_router
from app.routes.portal import router as portal_router
from app.routes.scenario import router as scenario_router
from app.services.state import initialize_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load initial network data and compute assessments when the server starts."""
    initialize_store()
    yield


app = FastAPI(
    title="Quantum-Readiness Network Map API",
    version="0.1.0",
    description="Backend API for assessing supplier Post-Quantum Cryptography readiness.",
    lifespan=lifespan,
)

# Allow React frontend (localhost:3000 / 5173) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(network_router)
app.include_router(partners_router)
app.include_router(evidence_router)
app.include_router(portal_router)
app.include_router(ask_next_router)
app.include_router(scenario_router)
app.include_router(benchmark_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    """Simple health check endpoint to verify the API is running."""
    return {"status": "ok"}
