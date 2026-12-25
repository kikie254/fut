"""Transparent independent-Poisson score model baseline.

This is a research baseline, not a trained production predictor. Expected-goal
inputs must come from a validated, timestamped feature pipeline.
"""
from __future__ import annotations

from math import exp, factorial, isfinite
from typing import Any


def _poisson_pmf(rate: float, goals: int) -> float:
    if not isfinite(rate) or rate < 0:
        raise ValueError("Expected-goal rates must be finite and non-negative.")
    return exp(-rate) * rate**goals / factorial(goals)


def predict_score_matrix(
    home_xg: float, away_xg: float, max_goals: int = 10
) -> dict[str, Any]:
    """Return a normalized score matrix and derived market probabilities.

    The independent-Poisson assumption is deliberately explicit. Dixon-Coles
    low-score dependence correction and parameter fitting are future milestones.
    """
    if not (isfinite(home_xg) and isfinite(away_xg)):
        raise ValueError("Expected-goal rates must be finite numbers.")
    if not (0 <= home_xg <= 8 and 0 <= away_xg <= 8):
        raise ValueError("Expected-goal rates must be between 0 and 8.")
    if not (4 <= max_goals <= 15):
        raise ValueError("max_goals must be between 4 and 15.")

    home_p = [_poisson_pmf(home_xg, g) for g in range(max_goals + 1)]
    away_p = [_poisson_pmf(away_xg, g) for g in range(max_goals + 1)]
    raw = [[h * a for a in away_p] for h in home_p]
    total = sum(sum(row) for row in raw)
    matrix = [[value / total for value in row] for row in raw]

    home_win = draw = away_win = 0.0
    over_15 = over_25 = over_35 = btts = 0.0
    correct_scores: list[dict[str, float | str]] = []

    for home_goals, row in enumerate(matrix):
        for away_goals, probability in enumerate(row):
            if home_goals > away_goals:
                home_win += probability
            elif home_goals == away_goals:
                draw += probability
            else:
                away_win += probability
            if home_goals + away_goals > 1:
                over_15 += probability
            if home_goals + away_goals > 2:
                over_25 += probability
            if home_goals + away_goals > 3:
                over_35 += probability
            if home_goals > 0 and away_goals > 0:
                btts += probability
            correct_scores.append({
                "score": f"{home_goals}-{away_goals}",
                "probability": probability,
            })

    correct_scores.sort(key=lambda item: float(item["probability"]), reverse=True)
    return {
        "model": "independent_poisson_baseline_v0",
        "expected_goals": {"home": home_xg, "away": away_xg},
        "markets": {
            "home_win": home_win,
            "draw": draw,
            "away_win": away_win,
            "over_1_5": over_15,
            "over_2_5": over_25,
            "over_3_5": over_35,
            "under_2_5": 1.0 - over_25,
            "btts_yes": btts,
            "btts_no": 1.0 - btts,
            "double_chance_1x": home_win + draw,
            "double_chance_x2": draw + away_win,
            "double_chance_12": home_win + away_win,
        },
        "top_scores": correct_scores[:5],
        "score_matrix": matrix,
        "truncation_mass_removed": 1.0 - total,
        "warning": (
            "Baseline only. Inputs are not inferred from live data; no team form, "
            "lineups, injuries, Elo, xG feed, bookmaker odds or calibration is included."
        ),
    }
