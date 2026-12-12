from pathlib import Path

import pytest
from pydantic import ValidationError

from app.models.contracts import Assessment, EvidenceItem
from app.services.data_loader import NetworkStore
from app.services.mock_engine import assess_network_mock


def test_load_mock_network_json() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/mock_network.json"))

    assert len(store.partners) == 5
    assert "P-017" in store.partners
    assert len(store.edges) == 5
    assert len(store.evidence) == 4
    assert len(store.get_evidence_for_partner("P-017")) == 1


def test_load_partners_from_csv(tmp_path: Path) -> None:
    csv_file = tmp_path / "partners.csv"
    csv_file.write_text(
        "id,name,tier,sector,record_types,record_lifetime_years,criticality,migration_time_years\n"
        "P-900,Organiser Supplier,1,pharma,quality_record;partner_api,25,0.9,3.5\n",
        encoding="utf-8",
    )

    store = NetworkStore()
    store.load_partners_from_csv(csv_file)

    assert "P-900" in store.partners
    assert store.partners["P-900"].record_types == ["quality_record", "partner_api"]


def test_load_invalid_csv_raises_validation_error(tmp_path: Path) -> None:
    csv_file = tmp_path / "bad_partners.csv"
    csv_file.write_text(
        "id,name,tier,sector,record_types,record_lifetime_years,criticality,migration_time_years\n"
        "P-BAD,Bad Tier,9,pharma,quality_record,25,0.9,3.5\n",
        encoding="utf-8",
    )

    store = NetworkStore()
    with pytest.raises(ValidationError):
        store.load_partners_from_csv(csv_file)


def test_duplicate_evidence_id_raises_error() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/mock_network.json"))

    dup = EvidenceItem(
        id="EV-101",
        partner_id="P-017",
        type="attestation",
        source="portal",
        reliability=0.8,
        observed_at="2026-12-12T00:00:00Z",
        observed_value={"signing": "ML-DSA"},
    )
    with pytest.raises(ValueError, match="Duplicate EvidenceItem id"):
        store.add_evidence(dup)


def test_mock_engine_produces_valid_assessments() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/mock_network.json"))

    assessments = assess_network_mock(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=store.scenario,
    )

    assert len(assessments) == 5
    for assessment in assessments.values():
        assert isinstance(assessment, Assessment)
        assert 0.0 <= assessment.confidence <= 1.0
