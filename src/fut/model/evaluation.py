"""Proper scoring rules and calibration diagnostics for chronological FUT forecasts.

Metrics are descriptive. A model is not declared profitable from accuracy alone.
"""
from __future__ import annotations

from math import isfinite, log
from typing import Any, Iterable, Mapping

OUTCOMES = ("H", "D", "A")


def _probabilities(value: Mapping[str, float]) -> list[float]:
    probabilities = [float(value[key]) for key in OUTCOMES]
    if any(not isfinite(item) or item < 0 or item > 1 for item in probabilities):
        raise ValueError("1X2 probabilities must be finite values between 0 and 1.")
    if abs(sum(probabilities) - 1.0) > 1e-6:
        raise ValueError("1X2 probabilities must sum to one.")
    return probabilities


def evaluate_1x2(
    forecasts: Iterable[Mapping[str, Any]], bins: int = 10
) -> dict[str, Any]:
    """Evaluate timestamped 1X2 forecasts with log loss, Brier, RPS and calibration."""
    if not 2 <= bins <= 20:
        raise ValueError("Calibration bins must be between 2 and 20.")
    rows = list(forecasts)
    if not rows:
        return {"sample_size": 0, "status": "insufficient_data"}

    log_losses: list[float] = []
    brier_scores: list[float] = []
    ranked_scores: list[float] = []
    correct = 0
    confidence_rows: list[tuple[float, bool]] = []

    for row in rows:
        actual = str(row["actual"]).upper()
        if actual not in OUTCOMES:
            raise ValueError(f"Unknown 1X2 outcome: {actual}")
        p_home, p_draw, p_away = _probabilities(row["probabilities"])
        actual_index = OUTCOMES.index(actual)
        selected = (p_home, p_draw, p_away)[actual_index]
        log_losses.append(-log(max(selected, 1e-15)))
        targets = [1.0 if index == actual_index else 0.0 for index in range(3)]
        brier_scores.append(sum((p - target) ** 2 for p, target in zip(
            (p_home, p_draw, p_away), targets
        )))
        predicted_cumulative = (p_home, p_home + p_draw)
        actual_cumulative = (
            1.0 if actual_index == 0 else 0.0,
            1.0 if actual_index <= 1 else 0.0,
        )
        ranked_scores.append(sum(
            (predicted - target) ** 2
            for predicted, target in zip(predicted_cumulative, actual_cumulative)
        ) / 2)
        predicted_index = max(range(3), key=lambda index: (p_home, p_draw, p_away)[index])
        correct += int(predicted_index == actual_index)
        confidence_rows.append((max(p_home, p_draw, p_away), predicted_index == actual_index))

    calibration = []
    for index in range(bins):
        lower = index / bins
        upper = (index + 1) / bins
        bucket = [
            (confidence, correct_prediction)
            for confidence, correct_prediction in confidence_rows
            if lower <= confidence < upper or (index == bins - 1 and confidence == 1)
        ]
        if bucket:
            calibration.append({
                "lower": lower,
                "upper": upper,
                "count": len(bucket),
                "mean_confidence": sum(item[0] for item in bucket) / len(bucket),
                "observed_accuracy": sum(float(item[1]) for item in bucket) / len(bucket),
            })

    count = len(rows)
    return {
        "sample_size": count,
        "status": "descriptive_only",
        "log_loss": sum(log_losses) / count,
        "multiclass_brier_score": sum(brier_scores) / count,
        "ranked_probability_score": sum(ranked_scores) / count,
        "top_class_accuracy": correct / count,
        "calibration_by_top_class_confidence": calibration,
        "interpretation": (
            "Lower log loss, Brier and ranked probability score are better. "
            "Accuracy alone does not measure probability calibration or profitability."
        ),
    }
