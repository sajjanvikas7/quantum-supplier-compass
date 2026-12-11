"""Assessment baselines and Person A engine wrappers for benchmarking (Module E).

Includes:
1. `our_method`: Person A's actual engine (`backend/engine/`) with tier priors and calibrated tau.
2. `our_method_no_priors`: Person A's actual engine with uniform priors (no tier prior).
3. `criticality_only`: Ranks suppliers strictly by criticality without cryptographic evidence.
4. `naive_rsa_scan`: Deliberately simplistic baseline treating RSA/classical public TLS scan
   signals as a vulnerability indicator (NOT a technically complete assessment of quantum readiness).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .adapter import Config, TARGETS, run_person_a_engine
from .contracts import ObservedDataset, TrueSupplierState

UNIFORM_PRIORS = {
    1: (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
    2: (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
    3: (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0),
}

METHOD_LABELS: dict[str, dict[str, str]] = {
    "our_method": {
        "display_name": "Our Method (Person A Engine)",
        "description": "Person A's reliability-weighted evidence combination with tier priors and Mosca timeline risk.",
    },
    "our_method_no_priors": {
        "display_name": "Our Method, No Priors",
        "description": "Person A's engine using uniform (1/3, 1/3, 1/3) priors instead of tier-based priors.",
    },
    "criticality_only": {
        "display_name": "Criticality Only",
        "description": "Ranks suppliers strictly by partner/flow criticality without cryptographic evidence.",
    },
    "naive_rsa_scan": {
        "display_name": "Naive 'RSA = Vulnerable' Scan Flag",
        "description": (
            "Deliberately simplistic baseline: treats RSA/classical public TLS scan signals as a "
            "vulnerability indicator. NOT a technically complete assessment of quantum readiness."
        ),
    },
}


def evaluate_our_method(
    observed: ObservedDataset,
    cfg: Config | None = None,
) -> dict[str, Any]:
    """Run Person A's real engine with configured priors and sharpening exponent tau."""
    cfg = cfg or Config()
    res = run_person_a_engine(observed, cfg)
    scores = {pid: float(a.risk) for pid, a in res["assessments"].items()}
    return {"scores": scores, "assessments": res["assessments"]}


def evaluate_no_priors(
    observed: ObservedDataset,
    cfg: Config | None = None,
) -> dict[str, Any]:
    """Run Person A's real engine without tier priors (uniform priors across states)."""
    base_cfg = cfg or Config()
    no_prior_cfg = replace(base_cfg, priors=dict(UNIFORM_PRIORS))
    res = run_person_a_engine(observed, no_prior_cfg)
    scores = {pid: float(a.risk) for pid, a in res["assessments"].items()}
    return {"scores": scores, "assessments": res["assessments"]}


def evaluate_criticality_only(observed: ObservedDataset) -> dict[str, Any]:
    """Baseline 2: rank suppliers by criticality alone, ignoring all cryptographic evidence."""
    flow_crit_sum: dict[str, float] = {p.id: 0.0 for p in observed.partners}
    for edge in observed.edges:
        if edge.source_id in flow_crit_sum:
            flow_crit_sum[edge.source_id] += edge.volume_weight * edge.data_criticality

    max_fc = max(1e-9, max(flow_crit_sum.values(), default=1.0))
    scores: dict[str, float] = {}
    for p in observed.partners:
        scores[p.id] = float(0.4 * p.criticality + 0.6 * (flow_crit_sum[p.id] / max_fc))
    return {"scores": scores, "assessments": None}


def evaluate_naive_rsa_scan(observed: ObservedDataset) -> dict[str, Any]:
    """Baseline 1: deliberately simplistic public TLS RSA/classical scan indicator.

    IMPORTANT: This is NOT a technically complete assessment of quantum readiness.
    Public TLS scans only observe external transport settings and cannot reveal
    internal document signing, HSMs, or PKI readiness.
    """
    scans_by_partner: dict[str, list[dict[str, Any]]] = {p.id: [] for p in observed.partners}
    for ev in observed.evidence:
        if ev.type == "tls_scan" and ev.partner_id in scans_by_partner:
            scans_by_partner[ev.partner_id].append(ev.observed_value)

    scores: dict[str, float] = {}
    for idx, p in enumerate(observed.partners):
        scans = scans_by_partner[p.id]
        if not scans:
            # Unscanned partners get a low default score (no scan flag triggered)
            scores[p.id] = 0.15 + 1e-4 * (len(observed.partners) - idx)
            continue

        rsa_or_classical_hits = 0.0
        for s in scans:
            cert_alg = str(s.get("cert_signature_algorithm", "")).upper()
            kex = str(s.get("key_exchange", "")).upper()
            sig = str(s.get("signal", "")).lower()
            if "RSA" in cert_alg or "RSA" in kex:
                rsa_or_classical_hits += 1.0
            elif sig == "classical":
                rsa_or_classical_hits += 0.65

        # Normalize to [0.0, 1.0] plus tiny deterministic index tie-breaker
        base = min(1.0, rsa_or_classical_hits / max(1, len(scans)))
        scores[p.id] = float(0.25 + 0.75 * base - 1e-5 * idx) if base > 0 else 0.05
    return {"scores": scores, "assessments": None}


def extract_calibration_vectors(
    assessments: dict[str, Any],
    ground_truth: dict[str, TrueSupplierState],
) -> tuple[list[float], list[int], list[list[float]], list[int]]:
    """Extract aligned P(vulnerable) vectors and true state labels for ECE and Brier."""
    p_vuln: list[float] = []
    y_vuln: list[int] = []
    prob_vecs: list[list[float]] = []
    true_states: list[int] = []

    for pid in sorted(assessments):
        ass = assessments[pid]
        st = ground_truth[pid]
        for target, true_state in (("kem", st.kem_state), ("sig", st.sig_state)):
            vec = [float(x) for x in ass.probs[target]]
            p_vuln.append(vec[0])
            y_vuln.append(1 if true_state == 0 else 0)
            prob_vecs.append(vec)
            true_states.append(true_state)
    return p_vuln, y_vuln, prob_vecs, true_states
