# Frontend Integration Guide (Person D ↔ Person C)

## 1. Connecting the React Frontend (`quantum-supplier-compass`)

Person D's `src/lib/api.ts` already reads `VITE_API_BASE_URL`:

1. Start Person C's FastAPI backend:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```
2. Start Person D's React frontend with `VITE_API_BASE_URL` pointing to the backend:
   ```powershell
   $env:VITE_API_BASE_URL="http://localhost:8000"
   npm run dev
   ```
   *(CORS is enabled for `localhost:3000`, `localhost:5173`, and all origins.)*

---

## 2. Backend Endpoints Available

| Method & Path | Purpose | Notes for Frontend |
|---|---|---|
| `GET /health` | Health check | Returns `{"status": "ok"}` |
| `GET /network` | Map & ranking | Returns `partners` (50), `edges`, `assessments`, `ranking`, `scenario` |
| `GET /partners/{id}/assessment` | Partner card | Returns `partner`, `assessment`, `rank`, `evidence_trail` |
| `GET /partners/{id}/downstream` | Downstream & upgrade impact | Returns `own_risk`, `propagated_risk`, `dependents`, `dependent_details`, `upgrade_impact` |
| `GET /ask-next?k=5` | Value of Information | Returns top-`k` ranked evidence requests |
| `POST /evidence` | Submit attestation | Accepts `EvidenceItem` (supports `observed_value.status` or `target`/`value`); returns `before` & `after` |
| `POST /scenario` | Timeline slider & what-if | Accepts `ScenarioConfig`; returns updated `ranking`, `assessments`, and optional `what_if` |
| `GET /assumptions` | Assumptions panel | Returns priors, likelihoods, weights, `tau`, and scenario config |
| `GET /sensitivity?n=30` | Rank stability | Returns per-partner stability and `top_k_overlap` under ±30% perturbation |
| `GET /benchmark` | Closing chart | Returns Person B's cached `benchmark`, `calibration`, and `coverage_analysis` |
| `GET /portal` | Standalone attestation form | Offline HTML form for live supplier attestation demos |
