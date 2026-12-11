"""Load a partner network and evidence from JSON or CSV (for organiser-provided data). Validates loudly."""
import csv, json
from engine import Partner, Flow, Evidence, FLOW_TARGET, LIK

def _build(partners, flows, evidence):
    net = {}
    for p in partners:
        tier = int(p["tier"])
        if tier not in (1, 2, 3): raise ValueError(f"partner {p['id']}: tier must be 1, 2 or 3")
        net[p["id"]] = Partner(p["id"], p.get("name") or p["id"], tier, float(p["migration_time_years"]), [])
    for f in flows:
        src = f["partner_id"]
        if src not in net: raise ValueError(f"flow {f['id']}: unknown partner {src}")
        if f["type"] not in FLOW_TARGET: raise ValueError(f"flow {f['id']}: type must be one of {sorted(FLOW_TARGET)}")
        if f["to"] not in net: raise ValueError(f"flow {f['id']}: unknown counterparty {f['to']}")
        net[src].flows.append(Flow(f["id"], f["type"], f["to"], float(f["lifetime_years"]),
                                   float(f.get("weight") or 1.0), float(f.get("criticality") or 0.5)))
    ev = []
    for e in evidence:
        if e["partner_id"] not in net: raise ValueError(f"evidence: unknown partner {e['partner_id']}")
        if (e["type"], e["target"]) not in LIK: raise ValueError(f"evidence: unsupported type/target {e['type']}/{e['target']}")
        r = float(e.get("reliability") or 0.8)
        if not 0 <= r <= 1: raise ValueError("evidence: reliability must be in [0, 1]")
        ev.append(Evidence(e["partner_id"], e["type"], e["target"], e["value"], r, float(e.get("age_years") or 0.0)))
    return net, ev

def load_json(path):
    d = json.load(open(path))
    flows = [dict(f, partner_id=p["id"]) for p in d["partners"] for f in p.get("flows", [])]
    return _build(d["partners"], flows, d.get("evidence", []))

def _rows(path): return list(csv.DictReader(open(path, newline="")))

def load_csv(partners_csv, flows_csv, evidence_csv=None):
    return _build(_rows(partners_csv), _rows(flows_csv), _rows(evidence_csv) if evidence_csv else [])
