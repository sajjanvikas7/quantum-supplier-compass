"""Evaluation metrics for ranking accuracy, calibration, and confidence intervals."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Sequence

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class SummaryWithCI:
    """Mean and two-sided confidence interval over repeated synthetic worlds."""

    mean: float
    std: float
    ci_half_width: float
    ci_low: float
    ci_high: float
    n: int

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


def confidence_interval(values: Sequence[float], confidence: float = 0.95) -> SummaryWithCI:
    """Compute mean and Student-t confidence interval across repeated simulation worlds."""
    arr = np.asarray(values, dtype=float)
    n = int(arr.size)
    if n == 0:
        raise ValueError("Cannot compute confidence interval on empty sequence")
    mean = float(np.mean(arr))
    if n == 1:
        return SummaryWithCI(mean=mean, std=0.0, ci_half_width=0.0, ci_low=mean, ci_high=mean, n=1)
    std = float(np.std(arr, ddof=1))
    sem = std / np.sqrt(n)
    t_crit = float(stats.t.ppf(0.5 + confidence / 2.0, df=n - 1))
    hw = float(t_crit * sem)
    return SummaryWithCI(
        mean=round(mean, 4),
        std=round(std, 4),
        ci_half_width=round(hw, 4),
        ci_low=round(mean - hw, 4),
        ci_high=round(mean + hw, 4),
        n=n,
    )


def top_k_recall(
    predicted_scores: dict[str, float],
    true_scores: dict[str, float],
    k: int = 10,
) -> float:
    """Fraction of true top-k highest-risk partners captured in predicted top-k."""
    if not predicted_scores or not true_scores:
        raise ValueError("Score dictionaries must not be empty")
    k_eff = min(k, len(true_scores), len(predicted_scores))
    if k_eff <= 0:
        raise ValueError("k must be positive")

    pred_top = set(sorted(predicted_scores, key=lambda pid: (-predicted_scores[pid], pid))[:k_eff])
    true_top = set(sorted(true_scores, key=lambda pid: (-true_scores[pid], pid))[:k_eff])
    return float(len(pred_top & true_top) / k_eff)


def spearman_correlation(
    predicted_scores: dict[str, float],
    true_scores: dict[str, float],
) -> float:
    """Spearman rank correlation between predicted and true partner risk scores."""
    pids = sorted(true_scores)
    pred = np.array([predicted_scores[pid] for pid in pids], dtype=float)
    truth = np.array([true_scores[pid] for pid in pids], dtype=float)
    if np.std(pred) < 1e-12 or np.std(truth) < 1e-12:
        return 0.0
    corr, _ = stats.spearmanr(pred, truth)
    if np.isnan(corr):
        return 0.0
    return float(corr)


def expected_calibration_error(
    predicted_probs: Sequence[float],
    true_binary_labels: Sequence[int],
    n_bins: int = 10,
) -> tuple[float, list[dict[str, float | int]]]:
    """Compute Expected Calibration Error (ECE) and reliability-diagram bin statistics."""
    probs = np.asarray(predicted_probs, dtype=float)
    labels = np.asarray(true_binary_labels, dtype=float)
    if probs.size == 0 or probs.size != labels.size:
        raise ValueError("predicted_probs and true_binary_labels must have equal non-zero length")

    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bins: list[dict[str, float | int]] = []
    n_total = float(probs.size)

    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        if b == n_bins - 1:
            mask = (probs >= lo) & (probs <= hi)
        else:
            mask = (probs >= lo) & (probs < hi)
        count = int(mask.sum())
        if count == 0:
            continue
        mean_pred = float(np.mean(probs[mask]))
        obs_freq = float(np.mean(labels[mask]))
        ece += (count / n_total) * abs(obs_freq - mean_pred)
        bins.append(
            {
                "bin_low": round(float(lo), 2),
                "bin_high": round(float(hi), 2),
                "count": count,
                "mean_predicted": round(mean_pred, 4),
                "observed_frequency": round(obs_freq, 4),
            }
        )
    return float(ece), bins


def brier_score(
    predicted_probs: Sequence[float],
    true_binary_labels: Sequence[int],
) -> float:
    """Binary Brier score (mean squared probability error) for P(vulnerable)."""
    probs = np.asarray(predicted_probs, dtype=float)
    labels = np.asarray(true_binary_labels, dtype=float)
    if probs.size == 0 or probs.size != labels.size:
        raise ValueError("predicted_probs and true_binary_labels must have equal non-zero length")
    return float(np.mean((probs - labels) ** 2))


def multiclass_brier_score(
    predicted_prob_vectors: Sequence[Sequence[float]],
    true_state_indices: Sequence[int],
) -> float:
    """Three-state Brier score across (vulnerable, transitioning, ready)."""
    probs = np.asarray(predicted_prob_vectors, dtype=float)
    idx = np.asarray(true_state_indices, dtype=int)
    if probs.shape[0] == 0 or probs.shape[0] != idx.size:
        raise ValueError("Mismatched multiclass Brier inputs")
    one_hot = np.eye(probs.shape[1])[idx]
    return float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))
