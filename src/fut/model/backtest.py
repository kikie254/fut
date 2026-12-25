"""Leakage-aware expanding-window backtest for FUT's results-only baseline."""
from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Any, Iterable

from fut.fixture_forecast import estimate_fixture_expected_goals
from fut.model.evaluation import evaluate_1x2
from fut.model.poisson import predict_score_matrix


def _outcome(home_score: int, away_score: int) -> str:
    if home_score > away_score:
        return "H"
    if home_score < away_score:
        return "A"
    return "D"


def _league_frequency(history: list[dict[str, Any]]) -> dict[str, float]:
    counts = Counter(
        _outcome(int(row["home_score"]), int(row["away_score"]))
        for row in history
        if row.get("home_score") is not None and row.get("away_score") is not None
    )
    total = sum(counts.values()) + 3
    return {key: (counts[key] + 1) / total for key in ("H", "D", "A")}


def run_walk_forward_backtest(
    matches: Iterable[dict[str, Any]], minimum_history: int = 30
) -> dict[str, Any]:
    """Forecast each match using only earlier calendar dates in its competition.

    This deliberately excludes all same-day matches from the feature history,
    even if kickoff timestamps exist, to avoid accidental ordering leakage.
    It evaluates the independent-Poisson baseline against a smoothed
    league-frequency baseline. It does not simulate betting without archived odds.
    """
    if minimum_history < 1:
        raise ValueError("minimum_history must be positive.")
    rows = [
        dict(row) for row in matches
        if row.get("home_score") is not None and row.get("away_score") is not None
    ]
    for row in rows:
        date.fromisoformat(str(row["match_date"])[:10])
        for key in ("competition_id", "home_team_id", "away_team_id"):
            if key not in row:
                raise ValueError(f"Missing required backtest field: {key}")
        if int(row["home_team_id"]) == int(row["away_team_id"]):
            raise ValueError("A fixture cannot contain the same team twice.")

    rows.sort(key=lambda row: (
        str(row["match_date"])[:10], int(row["competition_id"]),
        int(row["home_team_id"]), int(row["away_team_id"])
    ))
    predictions: list[dict[str, Any]] = []
    skipped = 0

    for current in rows:
        target_date = str(current["match_date"])[:10]
        history = [
            row for row in rows
            if int(row["competition_id"]) == int(current["competition_id"])
            and str(row["match_date"])[:10] < target_date
        ]
        if len(history) < minimum_history:
            skipped += 1
            continue

        estimate = estimate_fixture_expected_goals(
            home_team_id=int(current["home_team_id"]),
            away_team_id=int(current["away_team_id"]),
            competition_id=int(current["competition_id"]),
            target_date=target_date,
            history=history,
        )
        if not estimate["sufficient_sample"]:
            skipped += 1
            continue

        model = predict_score_matrix(estimate["home_xg"], estimate["away_xg"])
        markets = model["markets"]
        model_probabilities = {
            "H": markets["home_win"],
            "D": markets["draw"],
            "A": markets["away_win"],
        }
        baseline_probabilities = _league_frequency(history)
        actual = _outcome(int(current["home_score"]), int(current["away_score"]))
        predictions.append({
            "match_date": target_date,
            "competition_id": int(current["competition_id"]),
            "home_team_id": int(current["home_team_id"]),
            "away_team_id": int(current["away_team_id"]),
            "actual": actual,
            "probabilities": model_probabilities,
            "baseline_probabilities": baseline_probabilities,
            "home_xg": estimate["home_xg"],
            "away_xg": estimate["away_xg"],
            "history_matches": estimate["history_matches"],
            "model_version": "independent_poisson_results_only_v1",
            "leakage_policy": "strictly earlier calendar dates only",
        })

    model_metrics = evaluate_1x2(predictions)
    baseline_rows = [
        {"actual": row["actual"], "probabilities": row["baseline_probabilities"]}
        for row in predictions
    ]
    baseline_metrics = evaluate_1x2(baseline_rows)
    return {
        "status": "descriptive_only" if predictions else "insufficient_data",
        "model": "independent_poisson_results_only_v1",
        "minimum_history": minimum_history,
        "matches_considered": len(rows),
        "forecasts_evaluated": len(predictions),
        "matches_skipped": skipped,
        "model_metrics": model_metrics,
        "league_frequency_baseline_metrics": baseline_metrics,
        "predictions": predictions,
        "betting_roi": None,
        "closing_line_value": None,
        "limitations": [
            "Results-only model; no xG, lineups, injuries, rest, travel or player features.",
            "Same-day matches are excluded from history.",
            "No archived bookmaker odds are available, so ROI and closing-line value are not computed.",
            "Metrics are descriptive and require larger chronological holdout samples.",
        ],
    }
