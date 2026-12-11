import json, pytest
from engine import *
from .service import *
from .test_engine import tiny

def test_config_roundtrip_and_validation():
    c = config_from_dict({"tau": 1.5, "z": [5, 10, 20], "priors": {"1": [.2, .3, .5]}})
    assert c.tau == 1.5 and c.priors[1] == (.2, .3, .5)
    with pytest.raises(ValueError): config_from_dict({"bogus": 1})
    with pytest.raises(ValueError): config_from_dict({"priors": {"1": [.5, .5, .5]}})

def test_everything_is_json_serialisable():
    net = tiny(); ev = [Evidence("A", "attestation", "sig", "classical", .9)]; cfg = Config(n_worlds=300)
    for obj in (result_to_dict(run(net, ev, cfg), cfg), ask_next(net, ev, cfg), sensitivity(net, ev, cfg, n=5),
                assumptions(cfg), what_if(net, ev, cfg)):
        json.dumps(obj)

def test_what_if_reduces_risk_and_flags_breakage():
    net = tiny(); net["A"].tier = 1; net["A"].migration_time_years = 2.0
    ev = [Evidence("B", "attestation", "sig", "classical", .9), Evidence("B", "attestation", "kem", "classical", .9)]
    r = what_if(net, ev, Config(), {"tiers": [1], "deadline_years": 5})
    assert r["total_risk_after"] < r["total_risk_before"] and r["newly_compliant"] == ["A"]
    assert "B" in r["breaks"] and r["breaks"]["B"] == ["A"]

def test_what_if_flags_partners_that_cannot_meet_deadline():
    net = tiny(); net["A"].tier = 1; net["A"].migration_time_years = 9.0
    assert what_if(net, [], Config(), {"tiers": [1], "deadline_years": 5})["cannot_meet_deadline"] == ["A"]
