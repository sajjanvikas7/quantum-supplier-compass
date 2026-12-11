"""Calibration of sharpening exponent tau using separate selection and held-out seeds (Module F)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .adapter import Config, compute_ground_truth_risk
from .baselines import evaluate_our_method, extract_calibration_vectors
from .generator import generate_synthetic_world
from .metrics import (
    brier_score,
    confidence_interval,
    expected_calibration_error,
    top_k_recall,
)

DEFAULT_TAU_CANDIDATES: tuple[float, ...] = (1.0, 1.6, 2.0, 2.5)


def _evaluate_tau_grid(
    tau_values: Sequence[float],
    base_seed: int,
    n_worlds: int,
    n_suppliers: int,
    top_k: int,
    evidence_coverage: float,
    mismatch_levels: tuple[str, ...] = ("matched", "moderate", "severe"),
) -> dict[str, Any]:
    """Evaluate every tau candidate across mismatch levels on a fixed seed range."""
    results_by_tau: dict[str, Any] = {}

    # Pre-generate worlds once per mismatch level so all tau values face identical worlds
    worlds_by_level: dict[str, list[tuple[Any, dict[str, float]]]] = {}
    base_cfg = Config(top_k=top_k, seed=base_seed)
    for level_idx, level in enumerate(mismatch_levels):
        level_worlds = []
        for w_idx in range(n_worlds):
            w_seed = base_seed + level_idx * 10_000 + w_idx
            bundle = generate_synthetic_world(
                seed=w_seed,
                n_suppliers=n_suppliers,
                evidence_coverage=evidence_coverage,
                mismatch=level,
            )
            true_risk = compute_ground_truth_risk(bundle.observed, bundle.ground_truth, base_cfg)
            level_worlds.append((bundle, true_risk))
        worlds_by_level[level] = level_worlds

    for tau in tau_values:
        tau_key = f"{tau:.1f}"
        cfg_tau = Config(tau=float(tau), top_k=top_k, seed=base_seed)
        per_level: dict[str, Any] = {}

        for level in mismatch_levels:
            recalls: list[float] = []
            briers: list[float] = []
            pooled_probs: list[float] = []
            pooled_labels: list[int] = []

            for bundle, true_risk in worlds_by_level[level]:
                out = evaluate_our_method(bundle.observed, cfg_tau)
                recalls.append(top_k_recall(out["scores"], true_risk, k=top_k))
                p_v, y_v, _, _ = extract_calibration_vectors(out["assessments"], bundle.ground_truth)
                pooled_probs.extend(p_v)
                pooled_labels.extend(y_v)
                briers.append(brier_score(p_v, y_v))

            ece, bins = expected_calibration_error(pooled_probs, pooled_labels, n_bins=10)
            per_level[level] = {
                "ece": round(ece, 4),
                "brier_vulnerable": confidence_interval(briers).to_dict(),
                "top_k_recall": confidence_interval(recalls).to_dict(),
                "reliability_bins": bins,
            }

        eces = [per_level[lvl]["ece"] for lvl in mismatch_levels]
        rec_means = [per_level[lvl]["top_k_recall"]["mean"] for lvl in mismatch_levels]
        results_by_tau[tau_key] = {
            "tau": float(tau),
            "by_mismatch": per_level,
            "summary": {
                "mean_ece": round(float(np.mean(eces)), 4),
                "max_ece": round(float(np.max(eces)), 4),
                "mean_top_k_recall": round(float(np.mean(rec_means)), 4),
            },
        }
    return results_by_tau


def select_optimal_tau(selection_grid: dict[str, Any]) -> tuple[float, str]:
    """Select tau dynamically from selection-world results without assuming tau=2.0.

    Selection criterion: minimize `0.5 * mean_ece + 0.5 * max_ece` across all mismatch
    levels (rewards low average ECE while guarding against over-sharpening under severe drift),
    breaking ties by higher mean Top-k recall.
    """
    candidates = list(selection_grid.values())
    best = min(
        candidates,
        key=lambda item: (
            0.5 * item["summary"]["mean_ece"] + 0.5 * item["summary"]["max_ece"],
            -item["summary"]["mean_top_k_recall"],
        ),
    )
    chosen_tau = float(best["tau"])
    baseline = selection_grid.get("1.0")
    if abs(chosen_tau - 1.0) < 1e-9:
        explanation = (
            f"Selected tau = 1.0 (uncalibrated baseline) on dedicated selection worlds (separate from held-out evaluation seeds). "
            f"It achieved mean ECE = {best['summary']['mean_ece']:.4f}, worst-case (max) ECE = {best['summary']['max_ece']:.4f}, "
            f"and mean Top-k recall = {best['summary']['mean_top_k_recall']:.3f}. "
            f"Larger sharpening exponents (1.6, 2.0, 2.5) increased calibration error (over-confidence) on this synthetic generator."
        )
    elif baseline:
        b_mean_ece = baseline["summary"]["mean_ece"]
        b_rec = baseline["summary"]["mean_top_k_recall"]
        explanation = (
            f"Selected tau = {chosen_tau:.1f} on dedicated selection worlds (separate from held-out evaluation seeds). "
            f"Compared with uncalibrated tau = 1.0 (mean ECE = {b_mean_ece:.4f}, mean recall = {b_rec:.3f}), "
            f"tau = {chosen_tau:.1f} achieved mean ECE = {best['summary']['mean_ece']:.4f}, "
            f"worst-case (max) ECE = {best['summary']['max_ece']:.4f}, and mean Top-k recall = "
            f"{best['summary']['mean_top_k_recall']:.3f}. "
            f"This balances calibration improvement in matched/moderate worlds without over-sharpening under severe drift."
        )
    else:
        explanation = (
            f"Selected tau = {chosen_tau:.1f} minimizing 0.5*mean_ECE + 0.5*max_ECE across mismatch levels "
            f"(mean ECE = {best['summary']['mean_ece']:.4f}, max ECE = {best['summary']['max_ece']:.4f})."
        )
    return chosen_tau, explanation


def run_calibration_study(
    tau_values: Sequence[float] = DEFAULT_TAU_CANDIDATES,
    selection_seed: int = 1000,
    eval_seed: int = 20000,
    n_worlds: int = 35,
    n_suppliers: int = 50,
    top_k: int = 10,
    evidence_coverage: float = 0.60,
) -> dict[str, Any]:
    """Run tau selection on `selection_seed` worlds and final reporting on held-out `eval_seed` worlds."""
    if abs(selection_seed - eval_seed) < 5000:
        raise ValueError("selection_seed and eval_seed ranges must be disjoint (separated by >= 5000).")

    selection_grid = _evaluate_tau_grid(
        tau_values=tau_values,
        base_seed=selection_seed,
        n_worlds=n_worlds,
        n_suppliers=n_suppliers,
        top_k=top_k,
        evidence_coverage=evidence_coverage,
    )
    selected_tau, explanation = select_optimal_tau(selection_grid)

    held_out_grid = _evaluate_tau_grid(
        tau_values=tau_values,
        base_seed=eval_seed,
        n_worlds=n_worlds,
        n_suppliers=n_suppliers,
        top_k=top_k,
        evidence_coverage=evidence_coverage,
    )

    return {
        "caveat": (
            "tau was selected on synthetic selection worlds and evaluated on disjoint held-out synthetic worlds. "
            "Because real labelled partner data is not yet available, tau must be re-fit when real ground-truth data exists."
        ),
        "settings": {
            "tau_candidates": [float(t) for t in tau_values],
            "selection_seed_base": selection_seed,
            "held_out_eval_seed_base": eval_seed,
            "n_worlds_per_split": n_worlds,
            "n_suppliers": n_suppliers,
            "top_k": top_k,
            "evidence_coverage": evidence_coverage,
        },
        "selected_tau": selected_tau,
        "selection_explanation": explanation,
        "selection_results": selection_grid,
        "held_out_results": held_out_grid,
    }


def plot_calibration_charts(calibration_results: dict[str, Any], output_dir: str | Path) -> dict[str, Path]:
    """Generate tau-sweep and reliability-diagram plots from held-out calibration results."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    held = calibration_results["held_out_results"]
    taus = sorted(float(k) for k in held)
    sel_tau = float(calibration_results["selected_tau"])
    levels = ("matched", "moderate", "severe")
    colors = {"matched": "#1b7f79", "moderate": "#2563eb", "severe": "#dc2626"}

    # 1. Tau sweep: ECE and Top-k Recall vs tau
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), dpi=150)
    for lvl in levels:
        eces = [held[f"{t:.1f}"]["by_mismatch"][lvl]["ece"] for t in taus]
        recs = [held[f"{t:.1f}"]["by_mismatch"][lvl]["top_k_recall"]["mean"] for t in taus]
        ax1.plot(taus, eces, marker="o", lw=2, color=colors[lvl], label=lvl.capitalize())
        ax2.plot(taus, recs, marker="o", lw=2, color=colors[lvl], label=lvl.capitalize())

    for ax in (ax1, ax2):
        ax.axvline(sel_tau, color="#334155", ls="--", lw=1.4, label=f"Selected tau={sel_tau:.1f}")
        ax.set_xticks(taus)
        ax.set_xlabel("Sharpening exponent (tau)")
        ax.grid(True, alpha=0.25)
        ax.legend(frameon=False, fontsize=9)

    ax1.set_ylabel("Expected Calibration Error (lower is better)")
    ax1.set_title("Calibration Error vs. tau (Held-out Synthetic Worlds)")
    ax2.set_ylabel("Top-k Recall (higher is better)")
    ax2.set_title("Top-k Recall vs. tau (Held-out Synthetic Worlds)")
    fig.suptitle("Calibration Sweep on Held-Out Synthetic Worlds (Person A Engine)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    sweep_path = out / "calibration_tau_sweep.png"
    fig.savefig(sweep_path, bbox_inches="tight")
    plt.close(fig)

    # 2. Reliability diagram: compare selected tau against uncalibrated (1.0) or tau=2.0
    fig2, ax = plt.subplots(figsize=(6.4, 5.4), dpi=150)
    ax.plot([0, 1], [0, 1], ls="--", color="#64748b", lw=1.5, label="Perfect calibration")

    sel_key = f"{sel_tau:.1f}"
    if abs(sel_tau - 1.0) < 1e-9:
        plot_specs = [
            ("1.0", "moderate", "#2563eb", "o", "-", "Moderate mismatch, tau=1.0 (selected)"),
            ("1.0", "severe", "#dc2626", "^", "-", "Severe mismatch, tau=1.0 (selected)"),
            ("2.0", "moderate", "#94a3b8", "s", "--", "Moderate mismatch, tau=2.0 (sharpened)"),
        ]
    else:
        plot_specs = [
            ("1.0", "moderate", "#94a3b8", "s", "--", "Moderate mismatch, tau=1.0 (uncalibrated)"),
            (sel_key, "moderate", "#2563eb", "o", "-", f"Moderate mismatch, tau={sel_tau:.1f} (selected)"),
            (sel_key, "severe", "#dc2626", "^", "-", f"Severe mismatch, tau={sel_tau:.1f} (selected)"),
        ]
    for t_key, lvl, col, marker, ls, lbl in plot_specs:
        if t_key not in held:
            continue
        bins = held[t_key]["by_mismatch"][lvl]["reliability_bins"]
        if not bins:
            continue
        xs = [b["mean_predicted"] for b in bins]
        ys = [b["observed_frequency"] for b in bins]
        ax.plot(xs, ys, marker=marker, ls=ls, lw=2, color=col, label=lbl)

    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_xlabel("Predicted P(vulnerable)")
    ax.set_ylabel("Observed share truly vulnerable")
    ax.set_title("Reliability Diagram (Held-Out Synthetic Worlds)")
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig2.tight_layout()
    rel_path = out / "calibration_reliability.png"
    fig2.savefig(rel_path, bbox_inches="tight")
    plt.close(fig2)

    return {"tau_sweep_chart": sweep_path, "reliability_chart": rel_path}


def format_calibration_markdown(calibration_results: dict[str, Any]) -> str:
    """Format held-out calibration comparison table and explanation."""
    s = calibration_results["settings"]
    held = calibration_results["held_out_results"]
    lines = [
        "# Calibration Study: Sharpening Exponent tau (Held-Out Synthetic Worlds)",
        "",
        f"- **Selected tau:** `{calibration_results['selected_tau']:.1f}`",
        f"- **Why selected:** {calibration_results['selection_explanation']}",
        f"- **Caveat:** {calibration_results['caveat']}",
        f"- **Split details:** Selection seed base `{s['selection_seed_base']}`, "
        f"Held-out seed base `{s['held_out_eval_seed_base']}`, `{s['n_worlds_per_split']}` worlds per split.",
        "",
        "| tau | Matched ECE / Recall | Moderate ECE / Recall | Severe ECE / Recall |",
        "| --- | --- | --- | --- |",
    ]
    for t_key in sorted(held, key=lambda k: float(k)):
        row = held[t_key]["by_mismatch"]
        m_cell = f"{row['matched']['ece']:.3f} / {row['matched']['top_k_recall']['mean']:.3f}"
        mod_cell = f"{row['moderate']['ece']:.3f} / {row['moderate']['top_k_recall']['mean']:.3f}"
        sev_cell = f"{row['severe']['ece']:.3f} / {row['severe']['top_k_recall']['mean']:.3f}"
        lines.append(f"| {t_key} | {m_cell} | {mod_cell} | {sev_cell} |")
    return "\n".join(lines)


def save_calibration_outputs(calibration_results: dict[str, Any], output_dir: str | Path) -> dict[str, Path]:
    """Persist calibration JSON, Markdown summary, and PNG charts."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "calibration_results.json"
    md_path = out / "calibration_comparison.md"
    json_path.write_text(json.dumps(calibration_results, indent=2), encoding="utf-8")
    md_path.write_text(format_calibration_markdown(calibration_results), encoding="utf-8")
    charts = plot_calibration_charts(calibration_results, out)
    return {"json": json_path, "markdown": md_path, **charts}
