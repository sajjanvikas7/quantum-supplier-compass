"""Accuracy-versus-evidence-coverage analysis from 0% to 100% (Module G)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .adapter import Config, compute_ground_truth_risk
from .baselines import (
    METHOD_LABELS,
    evaluate_criticality_only,
    evaluate_naive_rsa_scan,
    evaluate_no_priors,
    evaluate_our_method,
)
from .contracts import MismatchConfig
from .generator import filter_observed_by_coverage, generate_synthetic_world
from .metrics import confidence_interval, spearman_correlation, top_k_recall

DEFAULT_COVERAGE_GRID: tuple[float, ...] = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)


def run_coverage_analysis(
    coverage_levels: Sequence[float] = DEFAULT_COVERAGE_GRID,
    n_suppliers: int = 50,
    top_k: int = 10,
    n_worlds: int = 40,
    seed: int = 8000,
    mismatch: str | MismatchConfig = "moderate",
    tau: float = 2.0,
) -> dict[str, Any]:
    """Evaluate ranking accuracy across evidence coverage from 0% to 100%."""
    engine_cfg = Config(tau=tau, top_k=top_k, seed=seed)
    methods = ("our_method", "our_method_no_priors", "criticality_only", "naive_rsa_scan")

    # Pre-generate full-coverage worlds once, then reveal evidence at each coverage level
    base_worlds = []
    for w_idx in range(n_worlds):
        w_seed = seed + w_idx
        bundle = generate_synthetic_world(
            seed=w_seed,
            n_suppliers=n_suppliers,
            evidence_coverage=1.0,
            mismatch=mismatch,
        )
        true_risk = compute_ground_truth_risk(bundle.observed, bundle.ground_truth, engine_cfg)
        base_worlds.append((w_seed, bundle, true_risk))

    curve_points: list[dict[str, Any]] = []
    for cov_idx, cov in enumerate(coverage_levels):
        rec_by_m: dict[str, list[float]] = {m: [] for m in methods}
        sp_by_m: dict[str, list[float]] = {m: [] for m in methods}

        for w_seed, bundle, true_risk in base_worlds:
            sub_obs = filter_observed_by_coverage(
                bundle,
                target_coverage=float(cov),
                seed=w_seed * 31 + cov_idx + 7,
            )
            outputs = {
                "our_method": evaluate_our_method(sub_obs, engine_cfg)["scores"],
                "our_method_no_priors": evaluate_no_priors(sub_obs, engine_cfg)["scores"],
                "criticality_only": evaluate_criticality_only(sub_obs)["scores"],
                "naive_rsa_scan": evaluate_naive_rsa_scan(sub_obs)["scores"],
            }
            for m in methods:
                rec_by_m[m].append(top_k_recall(outputs[m], true_risk, k=top_k))
                sp_by_m[m].append(spearman_correlation(outputs[m], true_risk))

        curve_points.append(
            {
                "coverage": round(float(cov), 2),
                "methods": {
                    m: {
                        "display_name": METHOD_LABELS[m]["display_name"],
                        "top_k_recall": confidence_interval(rec_by_m[m]).to_dict(),
                        "spearman": confidence_interval(sp_by_m[m]).to_dict(),
                    }
                    for m in methods
                },
            }
        )

    mm_name = mismatch.name if isinstance(mismatch, MismatchConfig) else str(mismatch)
    return {
        "synthetic_disclaimer": (
            "Synthetic-data benchmark curve measuring Person A's engine vs baselines across 0% to 100% evidence coverage."
        ),
        "settings": {
            "n_suppliers": n_suppliers,
            "top_k": top_k,
            "n_worlds": n_worlds,
            "seed": seed,
            "mismatch_level": mm_name,
            "tau": tau,
        },
        "curve": curve_points,
    }


def plot_accuracy_vs_coverage(coverage_results: dict[str, Any], output_dir: str | Path) -> Path:
    """Generate the closing-slide Accuracy vs Evidence Coverage chart (0% to 100%)."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    pts = coverage_results["curve"]
    xs = [p["coverage"] * 100.0 for p in pts]
    s = coverage_results["settings"]

    style_map = {
        "our_method": {"color": "#0f766e", "marker": "o", "ls": "-", "lw": 2.6, "label": "Our Method (Person A Engine)"},
        "our_method_no_priors": {"color": "#1d4ed8", "marker": "s", "ls": "--", "lw": 2.0, "label": "Our Method, No Priors"},
        "criticality_only": {"color": "#64748b", "marker": "^", "ls": "-.", "lw": 2.0, "label": "Criticality Only"},
        "naive_rsa_scan": {"color": "#dc2626", "marker": "D", "ls": ":", "lw": 2.0, "label": "Naive 'RSA = Vulnerable' Scan Flag (simplistic)"},
    }

    fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=160)
    for m_key, st in style_map.items():
        means = [p["methods"][m_key]["top_k_recall"]["mean"] for p in pts]
        lows = [p["methods"][m_key]["top_k_recall"]["ci_low"] for p in pts]
        highs = [p["methods"][m_key]["top_k_recall"]["ci_high"] for p in pts]
        ax.plot(xs, means, color=st["color"], marker=st["marker"], ls=st["ls"], lw=st["lw"], label=st["label"])
        ax.fill_between(xs, lows, highs, color=st["color"], alpha=0.12)

    ax.set_xlim(0, 100)
    ax.set_ylim(0.0, 1.0)
    ax.set_xticks(range(0, 101, 10))
    ax.set_xlabel("Partner Evidence Coverage (%)", fontsize=11)
    ax.set_ylabel(f"Top-{s['top_k']} Risk Ranking Recall (95% CI)", fontsize=11)
    ax.set_title(
        f"Ranking Accuracy vs. Evidence Coverage (Synthetic Worlds, {s['mismatch_level'].capitalize()} Mismatch)",
        fontsize=12.5,
        fontweight="bold",
    )
    ax.grid(True, alpha=0.25)
    ax.legend(loc="lower right", frameon=True, facecolor="white", edgecolor="#e2e8f0", fontsize=9)
    fig.text(
        0.5,
        -0.02,
        f"Synthetic benchmark (N={s['n_suppliers']} partners, {s['n_worlds']} worlds, tau={s['tau']}). "
        "Naive RSA scan is a deliberately simplistic baseline.",
        ha="center",
        fontsize=8.5,
        color="#475569",
    )
    fig.tight_layout()

    chart_path = out / "accuracy_vs_coverage.png"
    fig.savefig(chart_path, bbox_inches="tight")
    plt.close(fig)
    return chart_path


def save_coverage_outputs(coverage_results: dict[str, Any], output_dir: str | Path) -> dict[str, Path]:
    """Save coverage-analysis JSON and PNG chart."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "coverage_analysis.json"
    json_path.write_text(json.dumps(coverage_results, indent=2), encoding="utf-8")
    chart_path = plot_accuracy_vs_coverage(coverage_results, out)
    return {"json": json_path, "chart": chart_path}
