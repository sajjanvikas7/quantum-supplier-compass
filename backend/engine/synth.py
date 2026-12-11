"""Minimal synthetic world for engine tests. Role B owns the real generator (different process, mismatch levels)."""
import numpy as np
from engine import Flow, Partner, Evidence, Assessment, FLOW_TARGET, risk_all

def make_world(rng, n=50, scan_cov=.5, att_cov=.2, decouple=.35, overclaim=.25):
    ids = [f"P{i:02d}" for i in range(n)]; tiers = rng.choice([1, 2, 3], n, p=[.2, .4, .4])
    m = np.clip(rng.beta(2, 3, n) + (tiers == 1) * .1, 0, 1)
    state = lambda x: 0 if x < .35 else (1 if x < .6 else 2)
    net, truth, ev = {}, {}, []
    for i, pid in enumerate(ids):
        ks = state(m[i] + rng.normal(0, .12)); ss = state(m[i] - .08 + rng.normal(0, .12)); truth[pid] = (ks, ss)
        flows = []
        for j in range(int(rng.integers(2, 5))):
            to = ids[int(rng.choice([x for x in range(n) if x != i]))]; ft = str(rng.choice(list(FLOW_TARGET)))
            life = rng.uniform(20, 30) if ft == "quality_record" else rng.uniform(3, 30)
            flows.append(Flow(f"{pid}-f{j}", ft, to, float(life), float(rng.uniform(.5, 2)), float(rng.uniform(.2, 1))))
        net[pid] = Partner(pid, f"Partner {i}", int(tiers[i]), float(rng.uniform(1, 8) * (1.3 if tiers[i] == 3 else 1)), flows)
        if rng.random() < scan_cov:
            kv = "hybrid" if (ks == 2 or (ks == 1 and rng.random() < .4)) else "classical"
            if rng.random() < decouple: kv = "hybrid" if rng.random() < .3 else "classical"
            ev.append(Evidence(pid, "tls_scan", "kem", kv, .5, float(rng.uniform(0, 1))))
            ev.append(Evidence(pid, "tls_scan", "sig", "pqc" if (ss == 2 and rng.random() < .5) else "classical", .3, float(rng.uniform(0, 1))))
        if rng.random() < att_cov:
            for t, s in (("kem", ks), ("sig", ss)):
                val = ["classical", "migrating", "pqc"][s]
                if rng.random() < overclaim: val = "pqc"
                ev.append(Evidence(pid, "attestation", t, val, .8, float(rng.uniform(0, 1))))
    return net, truth, ev

def true_risk(net, truth, cfg):
    ass = {pid: Assessment(pid, {"kem": np.eye(3)[k], "sig": np.eye(3)[s]}, 1.0, [], []) for pid, (k, s) in truth.items()}
    return risk_all(net, ass, cfg)
