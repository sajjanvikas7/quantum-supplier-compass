"""Non-circular benchmark engine (Module E).

Evaluates Person A's real risk assessment engine against the three required baselines
across all three mismatch levels (matched, moderate, severe) over repeated synthetic worlds.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from .adapter import Config, compute_ground_truth_risk
from .baselines import (
    METHOD_LABELS,
    evaluate_criticality_only,
    evaluate_naive_rsa_scan,
    evaluate_no_priors,
    evaluate_our_method,
    extract_calibration_vectors,
)
from .contracts import MISMATCH_PRESETS, MismatchConfig
from .generator import generate_synthetic_world
from .metrics import (
    brier_score,
    confidence_interval,
    expected_calibration_error,
    multiclass_brier_score,
    spearman_correlation,
    top_k_recall,
)


@dataclass(frozen=True)
class BenchmarkSettings:
    """Configurable benchmark parameters (Module E)."""

    n_suppliers: int = 50
    top_k: int = 10
    n_worlds: int = 40
    seed: int = 5000
    evidence_coverage: float = 0.40
    tau: float = 2.0
    n_ece_bins: int = 10


def evaluate_single_mismatch_level(
    mismatch: str | MismatchConfig,
    settings: BenchmarkSettings | None = None,
) -> dict[str, Any]:
    """Run repeated synthetic worlds at one mismatch level and summarize all 4 methods."""
    cfg_bench = settings or BenchmarkSettings()
    mm_name = mismatch.name if isinstance(mismatch, MismatchConfig) else str(mismatch)
    engine_cfg = Config(tau=cfg_bench.tau, top_k=cfg_bench.top_k, seed=cfg_bench.seed)

    methods = ("our_method", "our_method_no_priors", "criticality_only", "naive_rsa_scan")
    per_world_recall: dict[str, list[float]] = {m: [] for m in methods}
    per_world_spearman: dict[str, list[float]] = {m: [] for m in methods}
    per_world_brier: dict[str, list[float]] = {m: [] for m in ("our_method", "our_method_no_priors")}
    per_world_multi_brier: dict[str, list[float]] = {m: [] for m in ("our_method", "our_method_no_priors")}
    pooled_probs: dict[str, list[float]] = {m: [] for m in ("our_method", "our_method_no_priors")}
    pooled_labels: dict[str, list[int]] = {m: [] for m in ("our_method", "our_method_no_priors")}

    for w_idx in range(cfg_bench.n_worlds):
        world_seed = cfg_bench.seed + w_idx
        bundle = generate_synthetic_world(
            seed=world_seed,
            n_suppliers=cfg_bench.n_suppliers,
            evidence_coverage=cfg_bench.evidence_coverage,
            mismatch=mismatch,
        )
        true_risk = compute_ground_truth_risk(bundle.observed, bundle.ground_truth, engine_cfg)

        outputs = {
            "our_method": evaluate_our_method(bundle.observed, engine_cfg),
            "our_method_no_priors": evaluate_no_priors(bundle.observed, engine_cfg),
            "criticality_only": evaluate_criticality_only(bundle.observed),
            "naive_rsa_scan": evaluate_naive_rsa_scan(bundle.observed),
        }

        for m in methods:
            scores = outputs[m]["scores"]
            per_world_recall[m].append(top_k_recall(scores, true_risk, k=cfg_bench.top_k))
            per_world_spearman[m].append(spearman_correlation(scores, true_risk))

            if outputs[m]["assessments"] is not None:
                p_v, y_v, p_vec, y_st = extract_calibration_vectors(outputs[m]["assessments"], bundle.ground_truth)
                pooled_probs[m].extend(p_v)
                pooled_labels[m].extend(y_v)
                per_world_brier[m].append(brier_score(p_v, y_v))
                per_world_multi_brier[m].append(multiclass_brier_score(p_vec, y_st))

    summary_methods: dict[str, Any] = {}
    for m in methods:
        entry: dict[str, Any] = {
            "display_name": METHOD_LABELS[m]["display_name"],
            "description": METHOD_LABELS[m]["description"],
            "top_k_recall": confidence_interval(per_world_recall[m]).to_dict(),
            "spearman": confidence_interval(per_world_spearman[m]).to_dict(),
        }
        if m in pooled_probs:
            ece, bins = expected_calibration_error(pooled_probs[m], pooled_labels[m], n_bins=cfg_bench.n_ece_bins)
            entry["ece"] = round(ece, 4)
            entry["brier_vulnerable"] = confidence_interval(per_world_brier[m]).to_dict()
            entry["brier_multiclass"] = confidence_interval(per_world_multi_brier[m]).to_dict()
            entry["reliability_bins"] = bins
        else:
            entry["ece"] = None
            entry["brier_vulnerable"] = None
            entry["brier_multiclass"] = None
        summary_methods[m] = entry

    return {
        "mismatch_level": mm_name,
        "settings": {
            "n_suppliers": cfg_bench.n_suppliers,
            "top_k": cfg_bench.top_k,
            "n_worlds": cfg_bench.n_worlds,
            "seed": cfg_bench.seed,
            "evidence_coverage": cfg_bench.evidence_coverage,
            "tau": cfg_bench.tau,
        },
        "methods": summary_methods,
    }


def run_full_benchmark(
    settings: BenchmarkSettings | None = None,
    mismatch_levels: tuple[str, ...] = ("matched", "moderate", "severe"),
) -> dict[str, Any]:
    """Evaluate all 4 methods across matched, moderate, and severe mismatch levels."""
    cfg_bench = settings or BenchmarkSettings()
    by_level = {}
    for level in mismatch_levels:
        by_level[level] = evaluate_single_mismatch_level(level, cfg_bench)

    return {
        "synthetic_disclaimer": (
            "All benchmark metrics are measured on synthetic partner worlds with known hidden ground truth. "
            "Results evaluate Person A's actual engine (`backend/engine/engine.py`) under controlled mismatch."
        ),
        "settings": {
            "n_suppliers": cfg_bench.n_suppliers,
            "top_k": cfg_bench.top_k,
            "n_worlds": cfg_bench.n_worlds,
            "seed": cfg_bench.seed,
            "evidence_coverage": cfg_bench.evidence_coverage,
            "tau": cfg_bench.tau,
        },
        "mismatch_presets": {
            k: {
                "public_scan_decoupling_d": MISMATCH_PRESETS[k].public_scan_decoupling,
                "attestation_overclaim_o": MISMATCH_PRESETS[k].attestation_overclaim,
            }
            for k in mismatch_levels
            if k in MISMATCH_PRESETS
        },
        "results_by_mismatch": by_level,
    }


def format_comparison_markdown(benchmark_results: dict[str, Any]) -> str:
    """Format a readable comparison table across all methods and mismatch levels."""
    s = benchmark_results["settings"]
    lines = [
        f"# Benchmark Comparison Table (Synthetic Worlds: N={s['n_suppliers']}, top_k={s['top_k']}, "
        f"worlds={s['n_worlds']}, coverage={s['evidence_coverage']:.0%}, tau={s['tau']})",
        "",
        "> Note: Naive 'RSA = Vulnerable' Scan Flag is a deliberately simplistic baseline, not a technically complete assessment of quantum readiness.",
        "",
        "| Mismatch Level | Method | Top-k Recall (95% CI) | Spearman (95% CI) | ECE | Brier (Vuln) |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for level, block in benchmark_results["results_by_mismatch"].items():
        for m_key, m_res in block["methods"].items():
            rec = m_res["top_k_recall"]
            sp = m_res["spearman"]
            ece = f"{m_res['ece']:.4f}" if m_res["ece"] is not None else "—"
            brier = (
                f"{m_res['brier_vulnerable']['mean']:.4f}"
                if m_res["brier_vulnerable"] is not None
                else "—"
            )
            lines.append(
                f"| {level} | {m_res['display_name']} | "
                f"{rec['mean']:.3f} (±{rec['ci_half_width']:.3f}) | "
                f"{sp['mean']:.3f} (±{sp['ci_half_width']:.3f}) | "
                f"{ece} | {brier} |"
            )
    return "\n".join(lines)


def save_benchmark_outputs(benchmark_results: dict[str, Any], output_dir: str | Path) -> dict[str, Path]:
    """Save benchmark JSON and Markdown comparison table."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "benchmark_results.json"
    md_path = out / "benchmark_comparison.md"
    json_path.write_text(json.dumps(benchmark_results, indent=2), encoding="utf-8")
    md_path.write_text(format_comparison_markdown(benchmark_results), encoding="utf-8")
    return {"json": json_path, "markdown": md_path}
