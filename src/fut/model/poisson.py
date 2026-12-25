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
    """Return a coherent score distribution and derived pre-match markets.

    Independent Poisson is an explicit baseline. It does not model low-score
    dependence, parameter uncertainty, lineups, injuries or live match state.
    """
    if not (isfinite(home_xg) and isfinite(away_xg)):
        raise ValueError("Expected-goal rates must be finite numbers.")
    if not (0 <= home_xg <= 8 and 0 <= away_xg <= 8):
        raise ValueError("Expected-goal rates must be between 0 and 8.")
    if not (4 <= max_goals <= 15):
        raise ValueError("max_goals must be between 4 and 15.")

    home_p = [_poisson_pmf(home_xg, goals) for goals in range(max_goals + 1)]
    away_p = [_poisson_pmf(away_xg, goals) for goals in range(max_goals + 1)]
    raw = [[home * away for away in away_p] for home in home_p]
    total = sum(sum(row) for row in raw)
    matrix = [[value / total for value in row] for row in raw]

    home_win = draw = away_win = btts = 0.0
    correct_scores: list[dict[str, float | str]] = []
    markets: dict[str, float] = {}

    for home_goals, row in enumerate(matrix):
        for away_goals, probability in enumerate(row):
            if home_goals > away_goals:
                home_win += probability
            elif home_goals == away_goals:
                draw += probability
            else:
                away_win += probability
            if home_goals > 0 and away_goals > 0:
                btts += probability
            correct_scores.append({
                "score": f"{home_goals}-{away_goals}",
                "probability": probability,
            })

    markets.update({
        "home_win": home_win,
        "draw": draw,
        "away_win": away_win,
        "btts_yes": btts,
        "btts_no": 1.0 - btts,
        "double_chance_1x": home_win + draw,
        "double_chance_x2": draw + away_win,
        "double_chance_12": home_win + away_win,
        "home_clean_sheet": sum(
            matrix[h][0] for h in range(max_goals + 1)
        ),
        "away_clean_sheet": sum(matrix[0]),
        "home_win_to_nil": sum(
            matrix[h][0] for h in range(1, max_goals + 1)
        ),
        "away_win_to_nil": sum(
            matrix[0][a] for a in range(1, max_goals + 1)
        ),
    })

    for half_goal in range(0, 6):
        line = half_goal + 0.5
        suffix = f"{half_goal + 1}_5"
        over_total = sum(
            probability
            for h, row in enumerate(matrix)
            for a, probability in enumerate(row)
            if h + a > line
        )
        home_over = sum(
            probability for h, row in enumerate(matrix) if h > line
            for probability in row
        )
        away_over = sum(
            probability for row in matrix for a, probability in enumerate(row)
            if a > line
        )
        markets[f"over_{suffix}_goals"] = over_total
        markets[f"under_{suffix}_goals"] = 1.0 - over_total
        markets[f"home_over_{suffix}_goals"] = home_over
        markets[f"home_under_{suffix}_goals"] = 1.0 - home_over
        markets[f"away_over_{suffix}_goals"] = away_over
        markets[f"away_under_{suffix}_goals"] = 1.0 - away_over

    total_goals = [
        (h + a, probability)
        for h, row in enumerate(matrix)
        for a, probability in enumerate(row)
    ]
    for exact in range(6):
        markets[f"exact_goals_{exact}"] = sum(
            probability for goals, probability in total_goals if goals == exact
        )
    markets["exact_goals_6_plus"] = sum(
        probability for goals, probability in total_goals if goals >= 6
    )
    markets["goals_0_1"] = sum(
        probability for goals, probability in total_goals if goals <= 1
    )
    markets["goals_2_3"] = sum(
        probability for goals, probability in total_goals if 2 <= goals <= 3
    )
    markets["goals_4_plus"] = sum(
        probability for goals, probability in total_goals if goals >= 4
    )

    margin_probabilities = {
        "home_win_by_1": 0.0,
        "home_win_by_2": 0.0,
        "home_win_by_3_plus": 0.0,
        "draw": draw,
        "away_win_by_1": 0.0,
        "away_win_by_2": 0.0,
        "away_win_by_3_plus": 0.0,
    }
    for h, row in enumerate(matrix):
        for a, probability in enumerate(row):
            difference = h - a
            if difference == 1:
                margin_probabilities["home_win_by_1"] += probability
            elif difference == 2:
                margin_probabilities["home_win_by_2"] += probability
            elif difference >= 3:
                margin_probabilities["home_win_by_3_plus"] += probability
            elif difference == -1:
                margin_probabilities["away_win_by_1"] += probability
            elif difference == -2:
                margin_probabilities["away_win_by_2"] += probability
            elif difference <= -3:
                margin_probabilities["away_win_by_3_plus"] += probability
    markets.update(margin_probabilities)

    for handicap in (-2.5, -1.5, -0.5, 0.5, 1.5, 2.5):
        sign = "m" if handicap < 0 else "p"
        token = f"{sign}{str(abs(handicap)).replace('.', '_')}"
        opposite = f"{'p' if sign == 'm' else 'm'}{str(abs(handicap)).replace('.', '_')}"
        home_cover = sum(
            probability
            for h, row in enumerate(matrix)
            for a, probability in enumerate(row)
            if h - a + handicap > 0
        )
        markets[f"asian_home_{token}"] = home_cover
        markets[f"asian_away_{opposite}"] = 1.0 - home_cover

    markets["over_1_5"] = markets["over_1_5_goals"]
    markets["over_2_5"] = markets["over_2_5_goals"]
    markets["over_3_5"] = markets["over_3_5_goals"]
    markets["under_2_5"] = markets["under_2_5_goals"]

    correct_scores.sort(key=lambda item: float(item["probability"]), reverse=True)
    return {
        "model": "independent_poisson_baseline_v0",
        "expected_goals": {"home": home_xg, "away": away_xg},
        "markets": markets,
        "top_scores": correct_scores[:10],
        "score_matrix": matrix,
        "truncation_mass_removed": 1.0 - total,
        "warning": (
            "Research baseline only. Expected-goal inputs are analyst assumptions, "
            "not verified live team statistics. No Dixon-Coles correction, fitted "
            "team parameters, xG feed, lineups, injuries or calibration is included."
        ),
    }
