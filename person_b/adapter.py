"""Adapter connecting Person B's observable datasets to Person A's real scoring engine.

This module imports Person A's unmodified engine from `backend/engine/` and ensures
that hidden ground-truth labels (`TrueSupplierState`) can never leak into scoring.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parent.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from engine import (  # noqa: E402
    FLOW_TARGET,
    STATES,
    TARGETS,
    Assessment,
    Config,
    Evidence,
    Flow,
    Partner,
    risk_all,
    run as engine_run,
)
from .contracts import ObservedDataset, TrueSupplierState  # noqa: E402


def assert_no_ground_truth_leak(observed: ObservedDataset) -> None:
    """Guardrail verifying no ground-truth attributes exist inside `observed`."""
    forbidden_keys = {"kem_state", "sig_state", "kem_label", "sig_label", "latent_modernisation"}
    for p in observed.partners:
        if any(hasattr(p, k) for k in forbidden_keys):
            raise AssertionError(f"Ground-truth leakage detected on PartnerRecord {p.id}")
    for ev in observed.evidence:
        if any(k in ev.observed_value for k in forbidden_keys):
            raise AssertionError(f"Ground-truth leakage detected in EvidenceItem {ev.id}")


def to_person_a_inputs(observed: ObservedDataset) -> tuple[dict[str, Partner], list[Evidence]]:
    """Convert Person B's `ObservedDataset` into Person A's `net` and `evidence` inputs."""
    assert_no_ground_truth_leak(observed)

    flows_by_partner: dict[str, list[Flow]] = {p.id: [] for p in observed.partners}
    for edge in observed.edges:
        if edge.source_id not in flows_by_partner:
            continue
        flows_by_partner[edge.source_id].append(
            Flow(
                id=edge.id,
                type=edge.flow_type,
                to=edge.target_id,
                lifetime_years=edge.record_lifetime_years,
                weight=edge.volume_weight,
                criticality=edge.data_criticality,
            )
        )

    net: dict[str, Partner] = {}
    for p in observed.partners:
        net[p.id] = Partner(
            id=p.id,
            name=p.name,
            tier=p.tier,
            migration_time_years=p.migration_time_years,
            flows=flows_by_partner[p.id],
        )

    ev_list: list[Evidence] = []
    for item in observed.evidence:
        val_obj = item.observed_value or {}
        target = str(val_obj.get("target", ""))
        signal = str(val_obj.get("signal", ""))
        age_years = float(val_obj.get("age_years", 0.0))
        if target in TARGETS and signal:
            ev_list.append(
                Evidence(
                    partner_id=item.partner_id,
                    type=item.type,
                    target=target,
                    value=signal,
                    reliability=float(item.reliability),
                    age_years=age_years,
                )
            )

    return net, ev_list


def run_person_a_engine(
    observed: ObservedDataset,
    cfg: Config | None = None,
) -> dict[str, Any]:
    """Run Person A's actual scoring engine on `observed` (never sees ground truth)."""
    cfg = cfg or Config()
    net, ev_list = to_person_a_inputs(observed)
    return engine_run(net, ev_list, cfg)


def compute_ground_truth_risk(
    observed: ObservedDataset,
    ground_truth: dict[str, TrueSupplierState],
    cfg: Config | None = None,
) -> dict[str, float]:
    """Compute true Mosca-style risk per partner using hidden ground-truth states.

    Used ONLY by the benchmark evaluator to construct the ground-truth risk ranking.
    """
    cfg = cfg or Config()
    net, _ = to_person_a_inputs(observed)
    true_ass: dict[str, Assessment] = {}
    for pid in net:
        st = ground_truth[pid]
        true_ass[pid] = Assessment(
            partner_id=pid,
            probs={
                "kem": np.eye(3)[st.kem_state],
                "sig": np.eye(3)[st.sig_state],
            },
            confidence=1.0,
            missing_evidence=[],
            explanation=[],
        )
    return risk_all(net, true_ass, cfg)
