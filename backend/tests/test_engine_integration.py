from pathlib import Path

from app.models.contracts import Assessment, ScenarioConfig
from app.services.data_loader import NetworkStore
from app.services.engine_adapter import (
    assess_network_real,
    run_ask_next_real,
    run_sensitivity_real,
    run_what_if_real,
)


def test_real_engine_on_sample_network() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/sample_network.json"))

    assessments, ranking = assess_network_real(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=ScenarioConfig(),
        edge_lifetimes=store.edge_lifetimes,
    )

    assert len(assessments) == 40
    assert len(ranking) == 40
    for item in assessments.values():
        assert isinstance(item, Assessment)
        assert "signatures" in item.probs
        assert "key_exchange" in item.probs
        assert item.downstream is not None


def test_real_engine_on_frozen_mock_json_format() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/mock_network.json"))

    assessments, ranking = assess_network_real(
        partners=store.partners,
        evidence=store.evidence,
        edges=store.edges,
        scenario=ScenarioConfig(),
    )

    assert len(assessments) == 5
    assert "P-017" in ranking
    assert assessments["P-017"].confidence > 0.0


def test_ask_next_sensitivity_and_what_if_real() -> None:
    store = NetworkStore()
    store.load_from_json(Path("data/sample_network.json"))
    cfg = ScenarioConfig(top_k=5)

    ask = run_ask_next_real(
        store.partners, store.evidence, store.edges, cfg, top=5, edge_lifetimes=store.edge_lifetimes
    )
    assert len(ask) == 5
    assert "partner_id" in ask[0]
    assert "uncertainty_reduction" in ask[0]

    sens = run_sensitivity_real(
        store.partners, store.evidence, store.edges, cfg, n=10, edge_lifetimes=store.edge_lifetimes
    )
    assert "stability" in sens
    assert "top_k_overlap" in sens

    what_if = run_what_if_real(
        store.partners, store.evidence, store.edges, cfg, edge_lifetimes=store.edge_lifetimes
    )
    assert "residual_exposure_share" in what_if
