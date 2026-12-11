"""Comprehensive test suite for Person B's Data, Scanner, and Benchmark modules."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from person_b.adapter import assert_no_ground_truth_leak, compute_ground_truth_risk, run_person_a_engine
from person_b.baselines import (
    evaluate_criticality_only,
    evaluate_naive_rsa_scan,
    evaluate_no_priors,
    evaluate_our_method,
)
from person_b.benchmark import BenchmarkSettings, run_full_benchmark
from person_b.calibration import run_calibration_study
from person_b.contracts import EVIDENCE_TYPES, FLOW_TYPES, MISMATCH_PRESETS, SECTORS
from person_b.coverage_analysis import plot_accuracy_vs_coverage, run_coverage_analysis
from person_b.generator import filter_observed_by_coverage, generate_synthetic_world, save_world_bundle
from person_b.metrics import brier_score, confidence_interval, expected_calibration_error, spearman_correlation, top_k_recall
from person_b.scanner import DEFAULT_SCAN_NOTE, build_offline_cached_scans, load_cached_scans, scan_public_tls_endpoint


def test_generator_reproducibility_and_coverage():
    w1 = generate_synthetic_world(seed=123, n_suppliers=50, evidence_coverage=0.40, mismatch="moderate")
    w2 = generate_synthetic_world(seed=123, n_suppliers=50, evidence_coverage=0.40, mismatch="moderate")
    assert w1.observed.to_dict() == w2.observed.to_dict()
    assert w1.ground_truth_to_dict() == w2.ground_truth_to_dict()
    assert len(w1.observed.partners) == 50
    assert len(w1.ground_truth) == 50


def test_all_sectors_tiers_flow_types_and_evidence_types_present():
    w = generate_synthetic_world(seed=7, n_suppliers=50, evidence_coverage=1.0, mismatch="matched")
    sectors = {p.sector for p in w.observed.partners}
    tiers = {p.tier for p in w.observed.partners}
    flows = {e.flow_type for e in w.observed.edges}
    ev_types = {ev.type for ev in w.observed.evidence}

    assert sectors.issubset(set(SECTORS)) and len(sectors) >= 5
    assert tiers == {1, 2, 3}
    assert set(FLOW_TYPES).issubset(flows)
    assert set(EVIDENCE_TYPES) == ev_types

    for ev in w.observed.evidence:
        assert ev.id and ev.partner_id and ev.source and ev.observed_at
        assert 0.0 <= ev.reliability <= 1.0
        assert isinstance(ev.observed_value, dict)
        assert ev.notes


def test_ground_truth_strictly_separated_from_observed(tmp_path: Path):
    w = generate_synthetic_world(seed=99, n_suppliers=25, evidence_coverage=0.80, mismatch="severe")
    assert_no_ground_truth_leak(w.observed)

    paths = save_world_bundle(w, tmp_path)
    obs_text = paths["observed"].read_text(encoding="utf-8")
    for forbidden in ("kem_state", "sig_state", "latent_modernisation"):
        assert forbidden not in obs_text

    gt_data = json.loads(paths["ground_truth"].read_text(encoding="utf-8"))
    assert len(gt_data["suppliers"]) == 25
    for st in w.ground_truth.values():
        assert st.kem_state in (0, 1, 2)
        assert st.sig_state in (0, 1, 2)


def test_mismatch_presets_increase_overclaiming():
    # Measure empirical attestation overclaim rate among non-ready suppliers across mismatch presets
    overclaim_rates = {}
    for preset in ("matched", "moderate", "severe"):
        overclaims = 0
        eligible = 0
        for sd in range(10, 20):
            w = generate_synthetic_world(seed=sd, n_suppliers=50, evidence_coverage=1.0, mismatch=preset)
            for ev in w.observed.evidence:
                if ev.type != "attestation":
                    continue
                target = ev.observed_value["target"]
                true_s = w.ground_truth[ev.partner_id].kem_state if target == "kem" else w.ground_truth[ev.partner_id].sig_state
                if true_s < 2:
                    eligible += 1
                    if ev.observed_value["signal"] == "pqc":
                        overclaims += 1
        overclaim_rates[preset] = overclaims / max(1, eligible)

    assert overclaim_rates["matched"] < overclaim_rates["moderate"] < overclaim_rates["severe"]
    assert MISMATCH_PRESETS["matched"].public_scan_decoupling == 0.15
    assert MISMATCH_PRESETS["moderate"].public_scan_decoupling == 0.35
    assert MISMATCH_PRESETS["severe"].public_scan_decoupling == 0.55


def test_person_a_engine_integration_and_zero_coverage():
    w = generate_synthetic_world(seed=11, n_suppliers=30, evidence_coverage=1.0, mismatch="moderate")
    zero_obs = filter_observed_by_coverage(w, 0.0, seed=1)
    assert zero_obs.evidence == []
    res_zero = run_person_a_engine(zero_obs)
    assert len(res_zero["ranking"]) == 30
    assert all(a.confidence == 0.0 for a in res_zero["assessments"].values())

    res_full = run_person_a_engine(w.observed)
    assert np.mean([a.confidence for a in res_full["assessments"].values()]) > 0.1


def test_scanner_blocks_private_hosts_and_caches(tmp_path: Path):
    with pytest.raises(ValueError):
        scan_public_tls_endpoint("P-001", "127.0.0.1")
    with pytest.raises(ValueError):
        scan_public_tls_endpoint("P-001", "localhost")

    w = generate_synthetic_world(seed=5, n_suppliers=10, evidence_coverage=1.0, mismatch="matched")
    cache_file = build_offline_cached_scans(w.observed.evidence, tmp_path / "cache.json")
    loaded = load_cached_scans(cache_file)
    assert loaded and all(item.type == "tls_scan" for item in loaded)
    assert all(DEFAULT_SCAN_NOTE in item.notes for item in loaded)


def test_scanner_live_path_with_mocked_socket():
    class FakeSSLSock:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def version(self): return "TLSv1.3"
        def cipher(self): return ("TLS_AES_256_GCM_SHA384", "TLSv1.3", 256)
        def getpeercert(self): return {"subject": ((("commonName", "example.com"),),)}

    class FakeSock:
        def __enter__(self): return self
        def __exit__(self, *args): return False

    with patch("person_b.scanner.socket.create_connection", return_value=FakeSock()), \
         patch("person_b.scanner.ssl.create_default_context") as mock_ctx, \
         patch("person_b.scanner.detect_openssl_35_plus", return_value=(False, "openssl not installed")):
        mock_ctx.return_value.wrap_socket.return_value = FakeSSLSock()
        items = scan_public_tls_endpoint("P-001", "example.com")
        assert len(items) == 2
        assert {i.observed_value["target"] for i in items} == {"kem", "sig"}
        assert items[0].notes == DEFAULT_SCAN_NOTE


def test_metrics_and_baselines_sanity():
    truth = {"A": 0.9, "B": 0.7, "C": 0.3, "D": 0.1}
    pred = {"A": 0.85, "B": 0.65, "C": 0.25, "D": 0.05}
    assert top_k_recall(pred, truth, k=2) == 1.0
    assert pytest.approx(spearman_correlation(pred, truth), abs=1e-9) == 1.0

    ece, _ = expected_calibration_error([0.9, 0.8, 0.2, 0.1], [1, 1, 0, 0], n_bins=5)
    assert ece < 0.2
    assert brier_score([1.0, 0.0], [1, 0]) == 0.0
    ci = confidence_interval([0.6, 0.7, 0.65, 0.75])
    assert ci.ci_low < ci.mean < ci.ci_high

    w = generate_synthetic_world(seed=22, n_suppliers=25, evidence_coverage=0.5, mismatch="moderate")
    assert len(evaluate_our_method(w.observed)["scores"]) == 25
    assert len(evaluate_no_priors(w.observed)["scores"]) == 25
    assert len(evaluate_criticality_only(w.observed)["scores"]) == 25
    assert len(evaluate_naive_rsa_scan(w.observed)["scores"]) == 25


def test_benchmark_calibration_and_coverage_end_to_end(tmp_path: Path):
    cal = run_calibration_study(
        selection_seed=100,
        eval_seed=10000,
        n_worlds=5,
        n_suppliers=20,
        top_k=5,
        evidence_coverage=0.6,
    )
    assert cal["selected_tau"] in (1.0, 1.6, 2.0, 2.5)
    assert "matched" in cal["held_out_results"]["1.0"]["by_mismatch"]

    bench = run_full_benchmark(
        BenchmarkSettings(n_suppliers=20, top_k=5, n_worlds=5, seed=300, evidence_coverage=0.4, tau=cal["selected_tau"])
    )
    assert set(bench["results_by_mismatch"].keys()) == {"matched", "moderate", "severe"}

    cov = run_coverage_analysis(n_suppliers=20, top_k=5, n_worlds=4, seed=400, tau=cal["selected_tau"])
    assert len(cov["curve"]) == 11
    chart = plot_accuracy_vs_coverage(cov, tmp_path)
    assert chart.exists() and chart.stat().st_size > 1000
