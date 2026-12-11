import json, pytest
from .loader import load_json, load_csv
from engine import run

def test_json_and_csv_load_and_run(tmp_path):
    d = {"partners": [{"id": "A", "tier": 1, "migration_time_years": 4, "flows": [{"id": "a1", "type": "quality_record", "to": "B", "lifetime_years": 25}]},
                      {"id": "B", "tier": 2, "migration_time_years": 3, "flows": []}],
         "evidence": [{"partner_id": "A", "type": "attestation", "target": "sig", "value": "classical", "reliability": 0.9}]}
    (tmp_path / "n.json").write_text(json.dumps(d))
    net, ev = load_json(tmp_path / "n.json"); assert run(net, ev)["ranking"][0] == "A"
    (tmp_path / "p.csv").write_text("id,name,tier,migration_time_years\nA,A,1,4\nB,B,2,3\n")
    (tmp_path / "f.csv").write_text("id,partner_id,type,to,lifetime_years,weight,criticality\na1,A,quality_record,B,25,1,0.5\n")
    net2, _ = load_csv(tmp_path / "p.csv", tmp_path / "f.csv"); assert len(net2["A"].flows) == 1

def test_bad_input_is_rejected(tmp_path):
    (tmp_path / "p.csv").write_text("id,name,tier,migration_time_years\nA,A,9,4\n")
    (tmp_path / "f.csv").write_text("id,partner_id,type,to,lifetime_years\n")
    with pytest.raises(ValueError): load_csv(tmp_path / "p.csv", tmp_path / "f.csv")
