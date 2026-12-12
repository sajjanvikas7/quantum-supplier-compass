"""Adapter connecting Person C's 5 frozen Pydantic contracts to Person A's engine/ package."""

from datetime import datetime, timezone
from pathlib import Path
import sys

from app.models.contracts import (
    Assessment,
    DownstreamInfo,
    Edge,
    EvidenceItem,
    Partner,
    ReadinessProbs,
    ScenarioConfig,
)

# Ensure Person A's engine/ folder is importable exactly as engine/service.py expects
_ENGINE_DIR = str(Path(__file__).resolve().parent.parent.parent / "engine")
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)

import engine as person_a_engine  # noqa: E402
import service as person_a_service  # noqa: E402

_SCENARIO_Z_PRESETS: dict[str, tuple[float, float, float]] = {
    "optimistic": (12.0, 20.0, 30.0),
    "central": (8.0, 15.0, 25.0),
    "pessimistic": (5.0, 10.0, 18.0),
}


def _compute_age_years(ev: EvidenceItem) -> float:
    """Compute evidence age in years from observed_value or observed_at."""
    if "age_years" in ev.observed_value:
        return max(0.0, float(ev.observed_value["age_years"]))
    try:
        ts = datetime.fromisoformat(ev.observed_at.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        return max(0.0, (now - ts).total_seconds() / (365.25 * 86400))
    except ValueError:
        return 0.0


def _normalize_value(raw_val: object, ev_type: str, target: str) -> str:
    """Map observed_value strings into Person A's categorical LIK keys."""
    text = str(raw_val).strip().lower()
    if ev_type == "tls_scan":
        if target == "kem":
            return "hybrid" if text in ("true", "hybrid", "pqc", "x25519mlkem768") or "mlkem" in text else "classical"
        return "pqc" if ("ml-dsa" in text or "slh-dsa" in text or text == "pqc") else "classical"

    if text in ("pqc", "ready") or "fips_203" in text or "fips_204" in text or "fips_205" in text or "ml-dsa" in text or "ml-kem" in text:
        return "pqc"
    if text in ("migrating", "transitioning", "in_progress"):
        return "migrating"
    return "classical"


def _to_engine_evidence(items: list[EvidenceItem]) -> list[person_a_engine.Evidence]:
    """Translate frozen EvidenceItem records into Person A's Evidence objects."""
    out: list[person_a_engine.Evidence] = []
    for ev in items:
        if ev.type == "contract":
            continue
        age = _compute_age_years(ev)
        val = ev.observed_value

        if "target" in val and ("value" in val or "signal" in val):
            target = str(val["target"]).lower()
            raw_signal = val["value"] if "value" in val else val["signal"]
            mapped_val = _normalize_value(raw_signal, ev.type, target)
            out.append(person_a_engine.Evidence(ev.partner_id, ev.type, target, mapped_val, ev.reliability, age))
            continue

        if "status" in val:
            # Support Person D's submitAttestationToApi() payload: {"status": "..."}
            for target in ("kem", "sig"):
                mapped_val = _normalize_value(val["status"], ev.type, target)
                out.append(person_a_engine.Evidence(ev.partner_id, ev.type, target, mapped_val, ev.reliability, age))
            continue

        if ev.type == "tls_scan":
            if "hybrid_kex" in val or "kex_group" in val:
                kex_raw = val.get("kex_group") or val.get("hybrid_kex")
                out.append(
                    person_a_engine.Evidence(
                        ev.partner_id, "tls_scan", "kem", _normalize_value(kex_raw, "tls_scan", "kem"), ev.reliability, age
                    )
                )
            if "cert_sig_alg" in val:
                out.append(
                    person_a_engine.Evidence(
                        ev.partner_id, "tls_scan", "sig", _normalize_value(val["cert_sig_alg"], "tls_scan", "sig"), ev.reliability, age
                    )
                )
            continue

        for key in ("kex_standard", "kem", "key_exchange"):
            if key in val:
                out.append(
                    person_a_engine.Evidence(
                        ev.partner_id, ev.type, "kem", _normalize_value(val[key], ev.type, "kem"), ev.reliability, age
                    )
                )
        for key in ("signing_status", "document_signing", "sig", "signatures"):
            if key in val:
                out.append(
                    person_a_engine.Evidence(
                        ev.partner_id, ev.type, "sig", _normalize_value(val[key], ev.type, "sig"), ev.reliability, age
                    )
                )
    return out


def _to_engine_network(
    partners: dict[str, Partner],
    edges: list[Edge],
    edge_lifetimes: dict[tuple[str, str, str], float] | None = None,
) -> dict[str, person_a_engine.Partner]:
    """Translate frozen Partner and Edge models into Person A's net dictionary."""
    lifetimes = edge_lifetimes or {}
    flows_by_partner: dict[str, list[person_a_engine.Flow]] = {pid: [] for pid in partners}

    for idx, edge in enumerate(edges):
        if edge.source_id not in partners:
            continue
        src_partner = partners[edge.source_id]
        life = lifetimes.get((edge.source_id, edge.target_id, edge.flow_type), src_partner.record_lifetime_years)
        flows_by_partner[edge.source_id].append(
            person_a_engine.Flow(
                id=f"{edge.source_id}-f{idx}",
                type=edge.flow_type,
                to=edge.target_id,
                lifetime_years=life,
                weight=edge.volume_weight,
                criticality=edge.data_criticality,
            )
        )

    net: dict[str, person_a_engine.Partner] = {}
    for pid, p in partners.items():
        net[pid] = person_a_engine.Partner(
            id=p.id,
            name=p.name,
            tier=p.tier,
            migration_time_years=p.migration_time_years,
            flows=flows_by_partner[pid],
        )
    return net


def _to_engine_config(scenario: ScenarioConfig) -> person_a_engine.Config:
    """Translate frozen ScenarioConfig into Person A's Config."""
    cfg_dict: dict = {
        "tau": scenario.tau,
        "top_k": scenario.top_k,
    }
    dist = scenario.quantum_years_distribution
    if isinstance(dist, str) and dist in _SCENARIO_Z_PRESETS:
        cfg_dict["z"] = _SCENARIO_Z_PRESETS[dist]
    elif isinstance(dist, dict):
        cfg_dict["z"] = (
            float(dist.get("min", 8.0)),
            float(dist.get("mode", 15.0)),
            float(dist.get("max", 25.0)),
        )

    if scenario.priors:
        cfg_dict["priors"] = scenario.priors
    if scenario.reliability_weights:
        cfg_dict["rel_mult"] = scenario.reliability_weights

    return person_a_service.config_from_dict(cfg_dict)


def assess_network_real(
    partners: dict[str, Partner],
    evidence: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
    edge_lifetimes: dict[tuple[str, str, str], float] | None = None,
) -> tuple[dict[str, Assessment], list[str]]:
    """Run Person A's engine and return (assessments_by_id, ranking)."""
    net = _to_engine_network(partners, edges, edge_lifetimes)
    ev_list = _to_engine_evidence(evidence)
    cfg = _to_engine_config(scenario)

    res = person_a_engine.run(net, ev_list, cfg)
    out = person_a_service.result_to_dict(res, cfg)

    assessments: dict[str, Assessment] = {}
    for pid, raw_a in out["assessments"].items():
        impact = person_a_engine.upgrade_impact(pid, res["dependents"], res["assessments"])
        assessments[pid] = Assessment(
            partner_id=pid,
            probs={
                "signatures": ReadinessProbs(**raw_a["probs"]["sig"]),
                "key_exchange": ReadinessProbs(**raw_a["probs"]["kem"]),
            },
            confidence=raw_a["confidence"],
            downstream=DownstreamInfo(
                dependents=list(out["dependents"].get(pid, [])),
                propagated_risk=raw_a["propagated_risk"],
                upgrade_impact=impact,
            ),
            risk={"central": raw_a["risk"]},
            missing_evidence=raw_a["missing_evidence"],
            explanation=raw_a["explanation"],
            recommended_action=raw_a["recommended_action"],
        )

    return assessments, list(out["ranking"])


def run_ask_next_real(
    partners: dict[str, Partner],
    evidence: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
    top: int = 10,
    edge_lifetimes: dict[tuple[str, str, str], float] | None = None,
) -> list[dict]:
    """Run Person A's Monte Carlo Ask-Next VOI engine."""
    net = _to_engine_network(partners, edges, edge_lifetimes)
    ev_list = _to_engine_evidence(evidence)
    cfg = _to_engine_config(scenario)
    return person_a_engine.ask_next(net, ev_list, cfg, top=top)


def run_sensitivity_real(
    partners: dict[str, Partner],
    evidence: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
    n: int = 30,
    edge_lifetimes: dict[tuple[str, str, str], float] | None = None,
) -> dict:
    """Run Person A's sensitivity analysis."""
    net = _to_engine_network(partners, edges, edge_lifetimes)
    ev_list = _to_engine_evidence(evidence)
    cfg = _to_engine_config(scenario)
    return person_a_engine.sensitivity(net, ev_list, cfg, n=n)


def run_what_if_real(
    partners: dict[str, Partner],
    evidence: list[EvidenceItem],
    edges: list[Edge],
    scenario: ScenarioConfig,
    mandate: dict | None = None,
    edge_lifetimes: dict[tuple[str, str, str], float] | None = None,
) -> dict:
    """Run Person A's what-if mandate simulator."""
    net = _to_engine_network(partners, edges, edge_lifetimes)
    ev_list = _to_engine_evidence(evidence)
    cfg = _to_engine_config(scenario)
    return person_a_service.what_if(net, ev_list, cfg, mandate=mandate)


def get_assumptions_real(scenario: ScenarioConfig) -> dict:
    """Expose all editable model assumptions from Person A's engine."""
    cfg = _to_engine_config(scenario)
    return person_a_service.assumptions(cfg)
