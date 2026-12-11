"""End-to-end runner for Person B's Data, Scanner, and Benchmark subsystem."""

from __future__ import annotations

import argparse
from pathlib import Path

from .benchmark import BenchmarkSettings, format_comparison_markdown, run_full_benchmark, save_benchmark_outputs
from .calibration import format_calibration_markdown, run_calibration_study, save_calibration_outputs
from .coverage_analysis import run_coverage_analysis, save_coverage_outputs
from .generator import generate_synthetic_world, save_world_bundle
from .scanner import build_offline_cached_scans


def run_pipeline(
    output_dir: str | Path | None = None,
    n_suppliers: int = 50,
    top_k: int = 10,
    n_worlds: int = 40,
    seed: int = 42,
) -> dict:
    """Execute all Person B deliverables and save outputs + charts."""
    out = Path(output_dir) if output_dir else Path(__file__).resolve().parent / "outputs"
    out.mkdir(parents=True, exist_ok=True)

    # 1. Sample 50-supplier dataset (observed vs hidden ground truth)
    sample_bundle = generate_synthetic_world(
        seed=seed,
        n_suppliers=n_suppliers,
        evidence_coverage=0.40,
        mismatch="moderate",
    )
    save_world_bundle(sample_bundle, out / "sample_network")

    # 2. Cached TLS scan outputs for offline demo
    full_scan_world = generate_synthetic_world(
        seed=seed + 1,
        n_suppliers=n_suppliers,
        evidence_coverage=1.0,
        mismatch="moderate",
    )
    build_offline_cached_scans(full_scan_world.observed.evidence, out / "cached_tls_scans.json")

    # 3. Module F: Calibration of sharpening exponent tau (disjoint selection vs held-out seeds)
    cal_results = run_calibration_study(
        selection_seed=1000,
        eval_seed=20000,
        n_worlds=max(20, n_worlds),
        n_suppliers=n_suppliers,
        top_k=top_k,
        evidence_coverage=0.60,
    )
    save_calibration_outputs(cal_results, out)
    selected_tau = float(cal_results["selected_tau"])

    # 4. Module E: Benchmark across all 3 mismatch levels using selected tau
    bench_settings = BenchmarkSettings(
        n_suppliers=n_suppliers,
        top_k=top_k,
        n_worlds=n_worlds,
        seed=5000,
        evidence_coverage=0.40,
        tau=selected_tau,
    )
    bench_results = run_full_benchmark(bench_settings)
    save_benchmark_outputs(bench_results, out)

    # 5. Module G: 0% to 100% evidence coverage analysis
    cov_results = run_coverage_analysis(
        n_suppliers=n_suppliers,
        top_k=top_k,
        n_worlds=n_worlds,
        seed=8000,
        mismatch="moderate",
        tau=selected_tau,
    )
    save_coverage_outputs(cov_results, out)

    print(format_calibration_markdown(cal_results))
    print()
    print(format_comparison_markdown(bench_results))
    print(f"\nAll Person B artifacts written to: {out}")
    return {
        "calibration": cal_results,
        "benchmark": bench_results,
        "coverage": cov_results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Person B Data, Scanner, and Benchmark pipeline.")
    parser.add_argument("--output-dir", default=None, help="Directory for generated JSONs and PNG charts.")
    parser.add_argument("--suppliers", type=int, default=50, help="Number of synthetic suppliers per world.")
    parser.add_argument("--top-k", type=int, default=10, help="Top-k cutoff for recall evaluation.")
    parser.add_argument("--worlds", type=int, default=40, help="Number of synthetic worlds per evaluation.")
    parser.add_argument("--seed", type=int, default=42, help="Seed for sample network generation.")
    args = parser.parse_args()
    run_pipeline(
        output_dir=args.output_dir,
        n_suppliers=args.suppliers,
        top_k=args.top_k,
        n_worlds=args.worlds,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
