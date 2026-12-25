"""Leakage-aware chronological splits and probability scoring metrics."""
from __future__ import annotations

from math import log
from typing import Any, Sequence


def chronological_split(
    records: Sequence[dict[str, Any]],
    train_fraction: float = 0.70,
    validation_fraction: float = 0.15,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Split records by kickoff timestamp; never shuffle historical matches."""
    if not 0 < train_fraction < 1:
        raise ValueError("train_fraction must be between 0 and 1.")
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction must be between 0 and 1.")
    if train_fraction + validation_fraction >= 1:
        raise ValueError("Train and validation fractions must sum to less than 1.")
    ordered = sorted(records, key=lambda row: row["kickoff_at"])
    if len(ordered) < 3:
        raise ValueError("At least three records are required for a chronological split.")
    train_end = int(len(ordered) * train_fraction)
    validation_end = train_end + int(len(ordered) * validation_fraction)
    train_end = max(1, min(train_end, len(ordered) - 2))
    validation_end = max(train_end + 1, min(validation_end, len(ordered) - 1))
    return ordered[:train_end], ordered[train_end:validation_end], ordered[validation_end:]


def evaluate_1x2(
    predictions: Sequence[Sequence[float]],
    outcomes: Sequence[int],
    epsilon: float = 1e-15,
) -> dict[str, float | int]:
    """Score 1X2 probabilities. Outcome classes: 0=home, 1=draw, 2=away."""
    if len(predictions) != len(outcomes) or not outcomes:
        raise ValueError("Predictions and outcomes must have equal non-zero lengths.")

    log_losses: list[float] = []
    brier_scores: list[float] = []
    correct = 0

    for probabilities, outcome in zip(predictions, outcomes):
        if len(probabilities) != 3:
            raise ValueError("Each 1X2 prediction must contain three probabilities.")
        if outcome not in (0, 1, 2):
            raise ValueError("Outcome must be 0 (home), 1 (draw), or 2 (away).")
        values = [float(value) for value in probabilities]
        if any(value < 0 or value > 1 for value in values):
            raise ValueError("Probabilities must be between 0 and 1.")
        if abs(sum(values) - 1.0) > 1e-6:
            raise ValueError("Each probability triplet must sum to one.")

        log_losses.append(-log(max(values[outcome], epsilon)))
        brier_scores.append(sum(
            (value - (1.0 if index == outcome else 0.0)) ** 2
            for index, value in enumerate(values)
        ))
        correct += int(max(range(3), key=values.__getitem__) == outcome)

    count = len(outcomes)
    accuracy = correct / count
    # Wilson score interval is more reliable than a normal approximation,
    # especially for smaller ongoing-season samples.
    z = 1.96
    denominator = 1.0 + z * z / count
    center = (accuracy + z * z / (2.0 * count)) / denominator
    margin = z * ((accuracy * (1.0 - accuracy) / count + z * z / (4.0 * count * count)) ** 0.5) / denominator
    return {
        "sample_size": count,
        "accuracy": accuracy,
        "accuracy_ci95": [max(0.0, center - margin), min(1.0, center + margin)],
        "mean_log_loss": sum(log_losses) / count,
        "mean_brier_score": sum(brier_scores) / count,
    }
