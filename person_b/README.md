# Person B: Data Generation, Public TLS Scanner, and Non-Circular Benchmarking

This folder contains **Person B's** complete subsystem for **Seeing the Unseen Quantum Risk in Your Partner Network**. It is isolated inside `person_b/` and evaluates **Person A's actual scoring engine** (`backend/engine/`) without modifying Person A, C, or D's code.

---

## Plain-English Guide (No Prior Background Needed)

1. **Synthetic Data & Hidden Ground Truth (`generator.py`, Modules A & B)**
   - Creates 50 fictional suppliers across 7 industries (Pharmaceuticals, Aerospace, Manufacturing, Logistics, Healthcare, Technology, Electronics) and 3 supply-chain tiers.
   - Connects them with directed flows (`signed_bill_of_lading`, `certificate_of_origin`, `quality_record`, `device_identity`, `partner_api`).
   - Gives every supplier a **secret ground-truth state** (`vulnerable`, `transitioning`, or `ready`) separately for **key exchange** (FIPS 203 ML-KEM) and **digital signatures** (FIPS 204 ML-DSA / FIPS 205 SLH-DSA).
   - Stores observable data separately from hidden ground truth so the scoring engine can never "cheat" by peeking at the answers.

2. **Non-Circular Evidence & Mismatch (`generator.py`, Modules C & D)**
   - Generates 4 evidence types: `tls_scan`, `attestation`, `questionnaire`, and `contract` metadata.
   - Instead of copying Person A's formula, evidence is generated from a hidden organisational modernisation score + noise, plus two realistic real-world failure modes:
     - **Public scan decoupling (`d`)**: a supplier's public website might look modern while internal document signing is still outdated (or vice versa).
     - **Attestation overclaiming (`o`)**: a supplier self-reports "PQC-ready" even when it is not.
   - Tested across three preset mismatch levels:
     - `matched`: `d = 0.15`, `o = 0.10`
     - `moderate`: `d = 0.35`, `o = 0.25`
     - `severe`: `d = 0.55`, `o = 0.40`

3. **Public TLS Scanner (`scanner.py`)**
   - Safely checks public HTTPS endpoints with a single standard TLS handshake (rate-limited, no invasive probing).
   - Checks TLS version, cipher suite, certificate type, and (if OpenSSL 3.5+ is installed) hybrid post-quantum key exchange.
   - Saves results to `outputs/cached_tls_scans.json` with low reliability and the note: *"Maturity signal, not proof of signing or PKI posture."*

4. **Benchmark Engine (`benchmark.py`, `baselines.py`, `metrics.py`, Module E)**
   - Evaluates **Person A's real engine** (`adapter.py`) against three baselines:
     1. **Naive 'RSA = Vulnerable' Scan Flag**: deliberately simplistic baseline that only looks at public TLS scans.
     2. **Criticality Only**: ignores cryptography completely and ranks purely by criticality.
     3. **Our Method, No Priors**: runs Person A's engine without tier-based priors.
   - Measures **Top-k Recall**, **Spearman Rank Correlation**, **Expected Calibration Error (ECE)**, **Brier Score**, and **95% Confidence Intervals**.

5. **Calibration (`calibration.py`, Module F)**
   - Tests sharpening exponent `tau` in `{1.0, 1.6, 2.0, 2.5}`.
   - Uses **separate random seeds** to choose `tau` (`selection_seed`) vs. report final calibration (`eval_seed`) so results are never evaluated on the same worlds used for tuning.
   - *Caveat:* All calibration is performed on synthetic worlds and must be re-fit if real labelled partner data becomes available.

6. **Accuracy vs. Coverage (`coverage_analysis.py`, Module G)**
   - Sweeps partner evidence coverage from **0% to 100%** and generates the closing chart (`outputs/accuracy_vs_coverage.png`).

---

## How to Run

From the repository root (`quantum-supplier-compass`):

```powershell
# 1. Run all unit & integration tests
.\.venv\Scripts\python.exe -m pytest person_b/tests -v

# 2. Run the full Person B pipeline (data, cached scans, calibration, benchmark, charts)
.\.venv\Scripts\python.exe -m person_b.run_all
```

Generated reports and charts are saved in `person_b/outputs/`.
