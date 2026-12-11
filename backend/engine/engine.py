"""PQC partner-network readiness engine (Role A). Stateless: data in, numbers out.

Pipeline: evidence -> posterior (per partner, key-exchange and signature) -> confidence
-> risk per flow vs quantum-timeline scenario -> downstream propagation -> ask-next -> sensitivity.
All numbers marked ASSUMPTION are expert judgement, exposed through Config.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, field, replace
import numpy as np

STATES = ("vulnerable", "transitioning", "ready")
TARGETS = ("kem", "sig")
# Which readiness governs each flow type (partner_api uses key exchange; see PDF 4.3a).
FLOW_TARGET = {"signed_bill_of_lading": "sig", "certificate_of_origin": "sig",
               "quality_record": "sig", "device_identity": "sig", "partner_api": "kem"}

@dataclass
class Flow:
    id: str
    type: str
    to: str                      # counterparty that relies on this flow
    lifetime_years: float        # X: how long the record must stay trustworthy
    weight: float = 1.0          # volume
    criticality: float = 0.5     # 0-1

@dataclass
class Partner:
    id: str
    name: str
    tier: int
    migration_time_years: float  # Y for a vulnerable partner
    flows: list = field(default_factory=list)   # flows this partner originates / serves

@dataclass
class Evidence:
    partner_id: str
    type: str                    # tls_scan | attestation | questionnaire
    target: str                  # kem | sig
    value: str                   # categorical, see LIK
    reliability: float = 0.8     # 0-1
    age_years: float = 0.0

@dataclass
class Assessment:
    partner_id: str
    probs: dict                  # {"kem": array(3), "sig": array(3)} over STATES
    confidence: float
    missing_evidence: list
    explanation: list
    risk: float = 0.0
    propagated_risk: float = 0.0

@dataclass
class Config:                    # ScenarioConfig + assumptions panel
    priors: dict = field(default_factory=lambda: {1: (.35, .35, .30), 2: (.5, .3, .2), 3: (.6, .25, .15)})  # ASSUMPTION
    rel_mult: dict = field(default_factory=dict)   # per-evidence-type reliability multiplier
    tau: float = 2.0             # sharpening exponent (calibrated on synthetic data only)
    z: tuple = (8.0, 15.0, 25.0) # years to quantum computer: triangular(min, mode, max)
    ty_ratio: float = 0.5        # ASSUMPTION: transitioning partner needs this share of Y
    alpha: float = 0.5           # propagation strength
    top_k: int = 5
    n_worlds: int = 1000
    seed: int = 0

# ASSUMPTION: P(observed value | state) for states (vulnerable, transitioning, ready).
_ATT = {"classical": (.85, .15, .03), "migrating": (.12, .70, .20), "pqc": (.03, .15, .77)}
LIK = {("tls_scan", "kem"): {"classical": (.9, .6, .15), "hybrid": (.1, .4, .85)},
       ("tls_scan", "sig"): {"classical": (.95, .8, .3), "pqc": (.05, .2, .7)},   # weak proxy
       ("attestation", "kem"): _ATT, ("attestation", "sig"): _ATT,
       ("questionnaire", "kem"): _ATT, ("questionnaire", "sig"): _ATT}
COVER_W = {"tls_scan": .2, "attestation": .5, "questionnaire": .3}

# ---------- 1. evidence -> probabilities, confidence ----------
def posterior(tier, evs, target, cfg):
    logp = np.log(np.array(cfg.priors[tier], float))
    used = []
    for e in evs:
        tab = LIK.get((e.type, target))
        if e.target != target or tab is None or e.value not in tab:
            continue
        r = min(1.0, max(0.0, e.reliability * cfg.rel_mult.get(e.type, 1.0)))
        logp += r * np.log(np.array(tab[e.value]))
        used.append(e)
    p = np.exp(logp - logp.max()); p /= p.sum()
    p = p ** cfg.tau; p /= p.sum()
    return p, used

def confidence(p, used):
    h = float(-(p * np.log(p + 1e-12)).sum() / math.log(3))
    cov = sum(COVER_W[t] for t in {e.type for e in used} if t in COVER_W)
    fresh = float(np.mean([math.exp(-e.age_years / 3) for e in used])) if used else 0.0
    return max(0.0, 1 - h) * cov * fresh

def assess_all(net, evidence, cfg):
    by = {}
    for e in evidence: by.setdefault(e.partner_id, []).append(e)
    out = {}
    for pid, pt in net.items():
        probs, confs, missing, expl = {}, [], [], []
        for t in TARGETS:
            p, used = posterior(pt.tier, by.get(pid, []), t, cfg)
            probs[t] = p; confs.append(confidence(p, used))
            label = "Key-exchange" if t == "kem" else "Signature"
            expl.append(f"{label} readiness: most likely {STATES[int(p.argmax())]} ({p.max():.0%}).")
            for e in used:
                expl.append(f"{e.type.replace('_', ' ')} reports '{e.value}' for {t} (reliability {e.reliability:.1f}).")
            for ty in COVER_W:
                if ty not in {e.type for e in used}:
                    missing.append(f"{ty}:{t}")
        out[pid] = Assessment(pid, probs, float(np.mean(confs)), missing, expl)
    return out

# ---------- 2. risk vs quantum timeline (Mosca: X + Y > Z) ----------
def _zs(cfg):
    lo, mo, hi = cfg.z
    return np.random.default_rng(cfg.seed).triangular(lo, mo, hi, 4000)

def flow_expo(partner, flow, zs, cfg):
    yv = partner.migration_time_years; yt = cfg.ty_ratio * yv
    return np.array([np.mean(flow.lifetime_years + yv > zs), np.mean(flow.lifetime_years + yt > zs), 0.0])

def _imp(f): return f.weight * f.criticality

def risk_all(net, ass, cfg):
    zs = _zs(cfg)
    norm = max(1e-9, max(sum(_imp(f) for f in p.flows) for p in net.values()))
    for pid, p in net.items():
        s = sum(_imp(f) * float(ass[pid].probs[FLOW_TARGET[f.type]] @ flow_expo(p, f, zs, cfg)) for f in p.flows)
        ass[pid].risk = s / norm
    return {pid: ass[pid].risk for pid in net}

# ---------- 3. downstream dependency view ----------
def propagate(net, ass, cfg):
    up = {pid: [] for pid in net}; deps = {pid: [] for pid in net}
    for u, p in net.items():
        tot = sum(_imp(f) for f in p.flows) or 1.0
        w = {}
        for f in p.flows:
            if f.to in net and f.to != u: w[f.to] = w.get(f.to, 0.0) + _imp(f) / tot
        for v, wv in w.items(): up[v].append((u, wv)); deps[u].append(v)
    for v in net:
        keep = 1 - ass[v].risk
        for u, wv in up[v]: keep *= (1 - cfg.alpha * wv * ass[u].risk)
        ass[v].propagated_risk = 1 - keep
    return deps

def upgrade_impact(uid, deps, ass):
    """Who is affected if partner uid moves to PQC/hybrid. ASSUMPTION: a vulnerable counterparty needs change."""
    out = []
    for v in deps[uid]:
        pv = float(np.mean([ass[v].probs[t][0] for t in TARGETS]))
        status = "unknown" if ass[v].confidence < 0.3 else ("needs_change" if pv > 0.5 else "compatible")
        out.append({"partner_id": v, "status": status, "p_vulnerable": round(pv, 3)})
    return out

def run(net, evidence, cfg=None):
    cfg = cfg or Config()
    ass = assess_all(net, evidence, cfg); risk_all(net, ass, cfg); deps = propagate(net, ass, cfg)
    return {"assessments": ass, "ranking": sorted(net, key=lambda p: -ass[p].risk), "dependents": deps}

def recommend(res, cfg):
    top = set(res["ranking"][:cfg.top_k]); out = {}
    for pid, a in res["assessments"].items():
        pv = float(np.mean([a.probs[t][0] for t in TARGETS])); pt = float(np.mean([a.probs[t][1] for t in TARGETS]))
        if a.confidence < 0.35: out[pid] = "request_attestation" if pid in top else "questionnaire_only"
        elif pid in top and pv > 0.5: out[pid] = "contract_clause_and_migration_plan"
        elif pid in top and pt > 0.4: out[pid] = "require_hybrid_by_date"
        else: out[pid] = "monitor"
    return out

# ---------- 4. ask next (Monte Carlo value of information) ----------
CAND = {"attestation": (0.7, 3.0), "questionnaire": (0.5, 1.0), "tls_scan": (0.3, 0.5)}  # ASSUMPTION: (quality, effort)

def _worlds(net, ass, cfg, rng):
    ids = list(net); n = cfg.n_worlds; zs = _zs(cfg)
    st = np.zeros((n, len(ids), 2), int)
    for i, pid in enumerate(ids):
        for j, t in enumerate(TARGETS):
            cum = np.cumsum(ass[pid].probs[t])
            st[:, i, j] = np.minimum((rng.random(n)[:, None] > cum[None, :]).sum(1), 2)
    norm = max(1e-9, max(sum(_imp(f) for f in p.flows) for p in net.values()))
    R = np.zeros((n, len(ids)))
    for i, pid in enumerate(ids):
        for f in net[pid].flows:
            R[:, i] += _imp(f) * flow_expo(net[pid], f, zs, cfg)[st[:, i, TARGETS.index(FLOW_TARGET[f.type])]]
    return ids, st, R / norm

def ask_next(net, evidence, cfg=None, top=10):
    cfg = cfg or Config(); rng = np.random.default_rng(cfg.seed + 1)
    ass = assess_all(net, evidence, cfg)
    ids, st, R = _worlds(net, ass, cfg, rng)
    k = min(cfg.top_k, len(ids))
    M = np.zeros(R.shape, bool); np.put_along_axis(M, np.argsort(-R, 1)[:, :k], True, 1)
    def U(Ms):  # boundary uncertainty: sum of Bernoulli variances of top-k membership (small-sample corrected)
        n = len(Ms); q = Ms.mean(0); return float((q * (1 - q)).sum() * n / max(n - 1, 1))
    U0 = U(M); have = {(e.partner_id, e.type, e.target) for e in evidence}; res = []
    for i, pid in enumerate(ids):
        for j, t in enumerate(TARGETS):
            eu = 0.0
            for s in range(3):
                m = st[:, i, j] == s
                eu += m.mean() * (U(M[m]) if m.sum() >= 30 else U0)
            voi = max(0.0, U0 - eu)
            for ty, (q, cost) in CAND.items():
                if (pid, ty, t) in have: continue
                qq = q if not (ty == "tls_scan" and t == "sig") else 0.15
                res.append({"partner_id": pid, "target": t, "evidence_type": ty,
                            "uncertainty_reduction": round(voi * qq, 4), "effort": cost,
                            "score": voi * qq / cost,
                            "why": f"{pid}'s {t} readiness is uncertain and affects who is in the top-{k}."})
    return sorted(res, key=lambda r: -r["score"])[:top]

# ---------- 5. sensitivity ----------
def sensitivity(net, evidence, cfg=None, n=30, scale=0.3, seed=0):
    cfg = cfg or Config(); rng = np.random.default_rng(seed)
    base = run(net, evidence, cfg)["ranking"][:cfg.top_k]; base_set = set(base)
    counts = {p: 0 for p in net}; jac = []
    for _ in range(n):
        pri = {}
        for tier, v in cfg.priors.items():
            a = np.array(v) * rng.uniform(1 - scale, 1 + scale, 3); pri[tier] = tuple(a / a.sum())
        rm = {ty: float(rng.uniform(1 - scale, 1 + scale)) for ty in COVER_W}
        top = set(run(net, evidence, replace(cfg, priors=pri, rel_mult=rm))["ranking"][:cfg.top_k])
        for p in top: counts[p] += 1
        jac.append(len(top & base_set) / len(top | base_set))
    return {"stability": {p: c / n for p, c in counts.items()}, "top_k_overlap": float(np.mean(jac)), "baseline_top_k": base}
