# Quantum-Readiness Network Map — Backend (Person C)

FastAPI backend, frozen JSON contracts, supplier attestation portal, and integration layer for **Code Red 2026 (Unisys PS 03)**.

---

## Project Structure

```text
app/
  main.py                  # FastAPI entrypoint, CORS, startup loader
  models/contracts.py      # 5 frozen Pydantic contracts
  routes/
    network.py             # GET /network
    partners.py            # GET /partners/{id}/assessment, GET /partners/{id}/downstream
    evidence.py            # POST /evidence (triggers engine recomputation)
    portal.py              # GET /portal (offline attestation form)
    ask_next.py            # GET /ask-next?k=
    scenario.py            # POST /scenario (slider + what-if mandate)
    benchmark.py           # GET /benchmark, GET /sensitivity, GET /assumptions
  services/
    data_loader.py         # JSON & CSV loader + in-memory NetworkStore
    engine_adapter.py      # Adapter to Person A's engine/ package
    state.py               # Shared store & recompute_all()
  templates/portal.html    # Self-contained offline attestation form
engine/                    # Person A's mathematical engine
data/                      # Cached offline datasets & Person B's benchmark outputs
tests/                     # Contract, loader, endpoint, and integration tests
```

---

## Run Locally (Windows PowerShell)

```powershell
# 1. Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 2. Start the FastAPI server
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

* **Swagger UI (API Docs):** http://127.0.0.1:8000/docs
* **Supplier Attestation Portal:** http://127.0.0.1:8000/portal
* **Health Check:** http://127.0.0.1:8000/health

---

## Run Tests (Offline)

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests engine
```

---

## Run with Docker Compose (Offline-Ready)

```powershell
docker compose up --build
```

The backend runs on `http://localhost:8000` using cached scan and benchmark data in `data/person_b/`—no external internet access required.

---

## Frontend Integration

See [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md) for connecting Person D's React app (`VITE_API_BASE_URL=http://localhost:8000`).
