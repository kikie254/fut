"""Dixon–Coles low-score dependence challenger.

Expected-goal features must be reconstructed as-of each historical kickoff by
the caller. Fit rho on an earlier training window; never fit it on evaluation
outcomes. This module does not promote itself or alter the incumbent model.
"""
from __future__ import annotations

from math import exp, factorial, isfinite, lgamma, log
from typing import Any, Sequence

from fut.evaluation import evaluate_1x2


def _validate_rates(home_xg: float, away_xg: float) -> None:
    if not (isfinite(home_xg) and isfinite(away_xg)):
        raise ValueError("Expected-goal rates must be finite.")
    if not (0.0 < home_xg <= 8.0 and 0.0 < away_xg <= 8.0):
        raise ValueError("Dixon-Coles expected-goal rates must be in (0, 8].")


def _tau(home_goals: int, away_goals: int, home_xg: float, away_xg: float, rho: float) -> float:
    if home_goals == 0 and away_goals == 0:
        return 1.0 - home_xg * away_xg * rho
    if home_goals == 0 and away_goals == 1:
        return 1.0 + home_xg * rho
    if home_goals == 1 and away_goals == 0:
        return 1.0 + away_xg * rho
    if home_goals == 1 and away_goals == 1:
        return 1.0 - rho
    return 1.0


def _poisson_pmf(rate: float, goals: int) -> float:
    return exp(-rate + goals * log(rate) - lgamma(goals + 1))


def score_probability(
    home_goals: int, away_goals: int, home_xg: float, away_xg: float, rho: float
) -> float:
    """Untruncated joint score probability with the four-cell DC correction."""
    _validate_rates(home_xg, away_xg)
    if home_goals < 0 or away_goals < 0 or not isinstance(home_goals, int) or not isinstance(away_goals, int):
        raise ValueError("Observed goals must be non-negative integers.")
    if not isfinite(rho) or not -0.25 <= rho <= 0.25:
        raise ValueError("rho must be finite and between -0.25 and 0.25.")
    correction = _tau(home_goals, away_goals, home_xg, away_xg, rho)
    if correction <= 0:
        return 0.0
    return (
        _poisson_pmf(home_xg, home_goals)
        * _poisson_pmf(away_xg, away_goals)
        * correction
    )


def predict_score_matrix(
    home_xg: float, away_xg: float, rho: float, max_goals: int = 10
) -> list[list[float]]:
    """Return a normalized score matrix after low-score dependence correction."""
    _validate_rates(home_xg, away_xg)
    if not isfinite(rho) or not -0.25 <= rho <= 0.25:
        raise ValueError("rho must be finite and between -0.25 and 0.25.")
    if not isinstance(max_goals, int) or not 4 <= max_goals <= 15:
        raise ValueError("max_goals must be an integer between 4 and 15.")
    raw = [
        [
            _poisson_pmf(home_xg, home) * _poisson_pmf(away_xg, away)
            * _tau(home, away, home_xg, away_xg, rho)
            for away in range(max_goals + 1)
        ]
        for home in range(max_goals + 1)
    ]
    if any(value < 0 for row in raw for value in row):
        raise ValueError("rho and expected-goal rates produce invalid score probabilities.")
    total = sum(sum(row) for row in raw)
    if not isfinite(total) or total <= 0:
        raise ValueError("Score probability grid could not be normalized.")
    return [[value / total for value in row] for row in raw]


def _validate_records(records: Sequence[dict[str, Any]]) -> None:
    for row in records:
        required = ("match_date", "home_xg", "away_xg", "home_goals", "away_goals")
        if any(key not in row for key in required):
            raise ValueError("Each match requires date, xG and observed-goal fields.")
        _validate_rates(float(row["home_xg"]), float(row["away_xg"]))
        if int(row["home_goals"]) < 0 or int(row["away_goals"]) < 0:
            raise ValueError("Observed goals must be non-negative.")


def fit_rho(
    training_matches: Sequence[dict[str, Any]], minimum_samples: int = 100
) -> dict[str, Any]:
    """Fit rho by training-window maximum likelihood using a fixed grid."""
    if len(training_matches) < minimum_samples:
        raise ValueError(f"At least {minimum_samples} training matches are required.")
    _validate_records(training_matches)
    candidates = [-0.15 + index * 0.0025 for index in range(121)]
    best_rho, best_loss = 0.0, float("inf")
    for rho in candidates:
        likelihoods = [
            score_probability(
                int(row["home_goals"]), int(row["away_goals"]),
                float(row["home_xg"]), float(row["away_xg"]), rho,
            )
            for row in training_matches
        ]
        if any(value <= 0 for value in likelihoods):
            continue
        loss = -sum(log(value) for value in likelihoods) / len(likelihoods)
        if loss < best_loss:
            best_rho, best_loss = rho, loss
    if not isfinite(best_loss):
        raise ValueError("No valid rho candidate for the training data.")
    return {
        "rho": best_rho,
        "training_sample_size": len(training_matches),
        "training_negative_log_likelihood": best_loss,
        "fit_policy": "maximum_likelihood_training_window_only",
        "rho_grid": [-0.15, 0.15, 0.0025],
    }


def evaluate_challenger(
    training_matches: Sequence[dict[str, Any]],
    evaluation_matches: Sequence[dict[str, Any]],
    minimum_training_samples: int = 100,
) -> dict[str, Any]:
    """Fit rho on an earlier window and compare DC with independent Poisson."""
    if not evaluation_matches:
        raise ValueError("At least one evaluation match is required.")
    _validate_records(training_matches)
    _validate_records(evaluation_matches)
    if max(str(row["match_date"]) for row in training_matches) >= min(
        str(row["match_date"]) for row in evaluation_matches
    ):
        raise ValueError("Training dates must be strictly earlier than evaluation dates.")
    fitted = fit_rho(training_matches, minimum_training_samples)
    dc_probs: list[list[float]] = []
    poisson_probs: list[list[float]] = []
    outcomes: list[int] = []
    for row in evaluation_matches:
        home_xg, away_xg = float(row["home_xg"]), float(row["away_xg"])
        matrix = predict_score_matrix(home_xg, away_xg, fitted["rho"])
        dc_probs.append([
            sum(matrix[h][a] for h in range(len(matrix)) for a in range(len(matrix)) if h > a),
            sum(matrix[h][h] for h in range(len(matrix))),
            sum(matrix[h][a] for h in range(len(matrix)) for a in range(len(matrix)) if h < a),
        ])
        independent = predict_score_matrix(home_xg, away_xg, 0.0)
        poisson_probs.append([
            sum(independent[h][a] for h in range(len(independent)) for a in range(len(independent)) if h > a),
            sum(independent[h][h] for h in range(len(independent))),
            sum(independent[h][a] for h in range(len(independent)) for a in range(len(independent)) if h < a),
        ])
        hg, ag = int(row["home_goals"]), int(row["away_goals"])
        outcomes.append(0 if hg > ag else 1 if hg == ag else 2)
    dc_metrics = evaluate_1x2(dc_probs, outcomes)
    poisson_metrics = evaluate_1x2(poisson_probs, outcomes)
    return {
        "model_name": "dixon_coles_challenger",
        "fit": fitted,
        "evaluation_sample_size": len(evaluation_matches),
        "evaluation_start": min(str(row["match_date"]) for row in evaluation_matches),
        "evaluation_end": max(str(row["match_date"]) for row in evaluation_matches),
        "dixon_coles": dc_metrics,
        "independent_poisson": poisson_metrics,
        "log_loss_improvement": poisson_metrics["mean_log_loss"] - dc_metrics["mean_log_loss"],
        "brier_improvement": poisson_metrics["mean_brier_score"] - dc_metrics["mean_brier_score"],
        "promotion_status": "not_promoted_requires_calibration_and_league_review",
    }
