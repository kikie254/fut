"""Transparent Elo rating utilities for football teams."""
from __future__ import annotations

from math import log1p


def expected_home_score(
    home_rating: float,
    away_rating: float,
    home_advantage: float = 65.0,
    scale: float = 400.0,
) -> float:
    """Expected home-team score on the Elo 0..1 scale."""
    if scale <= 0:
        raise ValueError("Elo scale must be positive.")
    exponent = (away_rating - (home_rating + home_advantage)) / scale
    return 1.0 / (1.0 + 10.0**exponent)


def update_ratings(
    home_rating: float,
    away_rating: float,
    home_goals: int,
    away_goals: int,
    k_factor: float = 20.0,
    home_advantage: float = 65.0,
) -> tuple[float, float]:
    """Apply a zero-sum Elo update after a completed match.

    The margin multiplier is conservative for one-goal results and increases
    gradually for larger winning margins. Ratings are not probabilities.
    """
    if home_goals < 0 or away_goals < 0:
        raise ValueError("Goals must be non-negative integers.")
    if not isinstance(home_goals, int) or not isinstance(away_goals, int):
        raise ValueError("Goals must be integers.")
    if k_factor <= 0:
        raise ValueError("K-factor must be positive.")

    expected = expected_home_score(home_rating, away_rating, home_advantage)
    actual = 1.0 if home_goals > away_goals else 0.5 if home_goals == away_goals else 0.0
    margin = abs(home_goals - away_goals)
    multiplier = 1.0 if margin <= 1 else log1p(margin) * 2.2 / (
        2.2 + 0.001 * abs(home_rating - away_rating)
    )
    delta = k_factor * multiplier * (actual - expected)
    return home_rating + delta, away_rating - delta
