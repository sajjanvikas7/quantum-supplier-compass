"""API-facing layer: config parsing, JSON serialisation, assumptions export, what-if mandate. Pure functions."""
import copy
import numpy as np
from engine import (Config, STATES, TARGETS, LIK, COVER_W, CAND, FLOW_TARGET, run, recommend,
                    risk_all, propagate, upgrade_impact)

def config_from_dict(d):
    d = dict(d or {}); bad = set(d) - set(Config.__dataclass_fields__)
    if bad: raise ValueError(f"unknown config keys: {sorted(bad)}")
    if "priors" in d:
        d["priors"] = {int(k): tuple(float(x) for x in v) for k, v in d["priors"].items()}
        for k, v in d["priors"].items():
            if len(v) != 3 or min(v) <= 0 or abs(sum(v) - 1) > 1e-6: raise ValueError(f"priors[{k}] must be 3 positive numbers summing to 1")
    if "z" in d:
        d["z"] = tuple(float(x) for x in d["z"])
        if not d["z"][0] <= d["z"][1] <= d["z"][2]: raise ValueError("z must satisfy min <= mode <= max")
    if d.get("tau", 1) <= 0: raise ValueError("tau must be > 0")
    return Config(**d)

def assessment_to_dict(a):
    return {"partner_id": a.partner_id,
            "probs": {t: {s: round(float(a.probs[t][i]), 4) for i, s in enumerate(STATES)} for t in TARGETS},
            "confidence": round(float(a.confidence), 4), "risk": round(float(a.risk), 4),
            "propagated_risk": round(float(a.propagated_risk), 4),
            "missing_evidence": list(a.missing_evidence), "explanation": list(a.explanation)}

def result_to_dict(res, cfg):
    rec = recommend(res, cfg)
    out = {pid: dict(assessment_to_dict(a), recommended_action=rec[pid]) for pid, a in res["assessments"].items()}
    return {"ranking": list(res["ranking"]), "assessments": out, "dependents": res["dependents"]}

def assumptions(cfg=None):
    """Everything the assumptions panel and the formula slide need. All values are expert judgement."""
    cfg = cfg or Config()
    return {"note": "All values are assumptions (expert judgement), editable; none are learned from real data.",
            "priors_by_tier": {str(k): dict(zip(STATES, v)) for k, v in cfg.priors.items()},
            "likelihoods": {f"{t}/{tg}": {val: dict(zip(STATES, p)) for val, p in tab.items()} for (t, tg), tab in LIK.items()},
            "coverage_weights": COVER_W, "reliability_multipliers": cfg.rel_mult,
            "tau": cfg.tau, "quantum_years_triangular_min_mode_max": list(cfg.z),
            "transitioning_migration_share": cfg.ty_ratio, "propagation_alpha": cfg.alpha, "top_k": cfg.top_k,
            "flow_to_readiness_target": FLOW_TARGET,
            "evidence_candidates_quality_effort": {k: {"quality": q, "effort": e} for k, (q, e) in CAND.items()}}

def what_if(net, evidence, cfg=None, mandate=None):
    """Mandate PQC readiness for given tiers by a deadline (years). Partners that can migrate in time comply with
    probability `compliance` (ASSUMPTION); the rest are flagged. Reports risk change, breakage and residual exposure."""
    cfg = cfg or Config(); m = {"tiers": [1], "deadline_years": 5.0, "compliance": 0.8}; m.update(mandate or {})
    c = float(m["compliance"]); ready = np.array([0.0, 0.0, 1.0])
    base = run(net, evidence, cfg); ass = copy.deepcopy(base["assessments"]); newly, late = [], []
    for pid, p in net.items():
        if p.tier not in m["tiers"]: continue
        if p.migration_time_years <= m["deadline_years"]:
            for t in TARGETS: ass[pid].probs[t] = (1 - c) * ass[pid].probs[t] + c * ready
            newly.append(pid)
        else: late.append(pid)
    risk_all(net, ass, cfg); deps = propagate(net, ass, cfg)
    breaks = {}
    for u in newly:
        for imp in upgrade_impact(u, deps, ass):
            if imp["status"] == "needs_change" and imp["partner_id"] not in newly:
                breaks.setdefault(imp["partner_id"], []).append(u)
    before = {p: float(base["assessments"][p].risk) for p in net}; after = {p: float(ass[p].risk) for p in net}
    tb, ta = sum(before.values()), sum(after.values())
    top = lambda r: sorted(r, key=lambda p: -r[p])[:cfg.top_k]
    delta = sorted(net, key=lambda p: after[p] - before[p])[:10]
    return {"mandate": m, "total_risk_before": round(tb, 4), "total_risk_after": round(ta, 4),
            "residual_exposure_share": round(ta / tb, 4) if tb else 0.0,
            "newly_compliant": newly, "cannot_meet_deadline": late, "breaks": breaks,
            "biggest_risk_reductions": [{"partner_id": p, "before": round(before[p], 4), "after": round(after[p], 4)} for p in delta],
            "top_k_before": top(before), "top_k_after": top(after)}
