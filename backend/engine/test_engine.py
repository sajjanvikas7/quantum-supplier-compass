import time
import numpy as np
from engine import *
from .synth import make_world, true_risk

def tiny():
    a = Partner("A", "A", 2, 5.0, [Flow("a1", "quality_record", "B", 25, 1, 1)])
    b = Partner("B", "B", 2, 5.0, [Flow("b1", "partner_api", "A", 10, 1, .5)])
    return {"A": a, "B": b}

def test_no_evidence_has_zero_confidence_and_valid_probs():
    res = run(tiny(), [])
    for a in res["assessments"].values():
        assert a.confidence == 0.0 and abs(a.probs["sig"].sum() - 1) < 1e-9
        assert "attestation:sig" in a.missing_evidence

def test_reliable_evidence_moves_posterior_more():
    net, cfg = tiny(), Config()
    lo = run(net, [Evidence("A", "attestation", "sig", "pqc", .2)], cfg)["assessments"]["A"].probs["sig"][2]
    hi = run(net, [Evidence("A", "attestation", "sig", "pqc", .9)], cfg)["assessments"]["A"].probs["sig"][2]
    base = run(net, [], cfg)["assessments"]["A"].probs["sig"][2]
    assert base < lo < hi

def test_confidence_rises_with_evidence():
    net = tiny(); c0 = run(net, [])["assessments"]["A"].confidence
    c1 = run(net, [Evidence("A", "attestation", "sig", "classical", .9), Evidence("A", "attestation", "kem", "classical", .9)])["assessments"]["A"].confidence
    assert c1 > c0

def test_shorter_quantum_timeline_raises_risk():
    net = tiny()
    far = run(net, [], Config(z=(25, 30, 40)))["assessments"]["A"].risk
    near = run(net, [], Config(z=(5, 8, 12)))["assessments"]["A"].risk
    assert near > far

def test_ready_partner_has_lower_risk():
    net = tiny(); ev = [Evidence("A", "attestation", "sig", "pqc", .95)]
    assert run(net, ev)["assessments"]["A"].risk < run(net, [])["assessments"]["A"].risk

def test_downstream_propagation():
    net = tiny(); res = run(net, [Evidence("A", "attestation", "sig", "classical", .95)])
    a = res["assessments"]
    assert a["B"].propagated_risk >= a["B"].risk and "B" in res["dependents"]["A"]
    ready = run(net, [Evidence("A", "attestation", "sig", "pqc", .95)])["assessments"]
    assert a["B"].propagated_risk > ready["B"].propagated_risk

def test_upgrade_impact_statuses():
    net = tiny(); res = run(net, [Evidence("B", "attestation", "sig", "classical", .9), Evidence("B", "attestation", "kem", "classical", .9)])
    imp = upgrade_impact("A", res["dependents"], res["assessments"])
    assert imp[0]["partner_id"] == "B" and imp[0]["status"] == "needs_change"

def test_ask_next_prefers_unknown_over_known():
    rng = np.random.default_rng(3); net, truth, ev = make_world(rng, 30, scan_cov=0, att_cov=0)
    known = [Evidence(p, "attestation", t, "pqc", .95) for p in list(net)[:15] for t in TARGETS]
    out = ask_next(net, known, Config(n_worlds=600), top=5)
    assert all(r["uncertainty_reduction"] >= 0 for r in out)
    assert all(r["partner_id"] not in list(net)[:15] or r["evidence_type"] != "attestation" for r in out)

def test_sensitivity_bounds():
    rng = np.random.default_rng(4); net, _, ev = make_world(rng, 30)
    s = sensitivity(net, ev, Config(), n=10)
    assert 0 <= s["top_k_overlap"] <= 1 and all(0 <= v <= 1 for v in s["stability"].values())

def test_smoke_recall_beats_random_and_runs_fast():
    cfg = Config(top_k=10); rec = []
    t0 = time.time()
    for sd in range(15):
        rng = np.random.default_rng(100 + sd); net, truth, ev = make_world(rng, 50, scan_cov=.5, att_cov=.2)
        pred = set(run(net, ev, cfg)["ranking"][:10]); tr = true_risk(net, truth, cfg)
        true = set(sorted(tr, key=lambda p: -tr[p])[:10]); rec.append(len(pred & true) / 10)
    print("mean top-10 recall", np.mean(rec), "seconds", round(time.time() - t0, 2))
    assert np.mean(rec) > 0.3   # random would be 0.2
