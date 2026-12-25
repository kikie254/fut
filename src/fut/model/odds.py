"""Bookmaker-style decimal pricing and margin removal for model probabilities.

Prices are mathematical outputs from an explicitly supplied probability model.
They are not market quotes and do not imply that the underlying model is accurate.
"""
from __future__ import annotations

from math import isfinite
from typing import Any, Mapping, Sequence


def _validated_probabilities(probabilities: Sequence[float]) -> list[float]:
    values = [float(value) for value in probabilities]
    if not values or any(not isfinite(value) or value < 0 or value > 1 for value in values):
        raise ValueError("Probabilities must be finite and between 0 and 1.")
    total = sum(values)
    if abs(total - 1.0) > 1e-6:
        raise ValueError("Mutually exclusive probabilities must sum to one.")
    return values


def remove_overround(
    decimal_odds: Sequence[float], method: str = "power"
) -> dict[str, Any]:
    """Estimate fair probabilities from a complete mutually-exclusive odds book.

    Supports proportional normalization and the power method. The power method
    solves sum((1 / odds) ** k) = 1 and is often less biased toward longshots.
    """
    odds = [float(value) for value in decimal_odds]
    if len(odds) < 2 or any(not isfinite(value) or value <= 1 for value in odds):
        raise ValueError("Provide at least two finite decimal odds greater than 1.")
    implied = [1.0 / value for value in odds]
    overround = sum(implied) - 1.0
    if overround < -1e-8:
        raise ValueError("The supplied book has an underround; check market completeness.")

    if method == "proportional":
        probabilities = [value / sum(implied) for value in implied]
    elif method == "power":
        low, high = 0.01, 10.0
        for _ in range(100):
            exponent = (low + high) / 2
            total = sum(value**exponent for value in implied)
            if total > 1:
                low = exponent
            else:
                high = exponent
        exponent = (low + high) / 2
        probabilities = [value**exponent for value in implied]
    else:
        raise ValueError("method must be 'power' or 'proportional'.")

    return {
        "method": method,
        "overround": overround,
        "implied_probabilities": implied,
        "fair_probabilities": probabilities,
        "fair_decimal_odds": [1.0 / value for value in probabilities],
    }


def _price_group(probabilities: Sequence[float], margin: float) -> dict[str, Any]:
    values = _validated_probabilities(probabilities)
    if not isfinite(margin) or not 0 <= margin <= 0.25:
        raise ValueError("Margin must be between 0 and 0.25.")
    fair_odds = [1.0 / value if value > 0 else None for value in values]
    offered = [1.0 / (value * (1.0 + margin)) if value > 0 else None for value in values]
    return {
        "fair_probabilities": values,
        "fair_decimal_odds": fair_odds,
        "modelled_book_odds": offered,
        "overround": sum(1.0 / price for price in offered if price is not None) - 1.0,
    }


def price_probability_markets(
    markets: Mapping[str, float],
    groups: Mapping[str, Sequence[str]],
    margin: float = 0.05,
) -> dict[str, Any]:
    """Price each mutually-exclusive market group without double-counting outcomes."""
    priced: dict[str, Any] = {}
    for group_name, selections in groups.items():
        missing = [selection for selection in selections if selection not in markets]
        if missing:
            raise ValueError(f"Missing probabilities for {group_name}: {', '.join(missing)}")
        group = _price_group([markets[key] for key in selections], margin)
        priced[group_name] = {
            "selections": {
                key: {
                    "probability": group["fair_probabilities"][index],
                    "fair_decimal_odds": group["fair_decimal_odds"][index],
                    "modelled_book_odds": group["modelled_book_odds"][index],
                }
                for index, key in enumerate(selections)
            },
            "target_margin": margin,
            "overround": group["overround"],
        }
    return {
        "method": "proportional_probability_margin",
        "margin": margin,
        "markets": priced,
        "notice": (
            "Modelled prices only. These are not live bookmaker quotes. "
            "Accuracy depends on the quality and calibration of the input probabilities."
        ),
    }


def build_pricing_groups(markets: Mapping[str, float]) -> dict[str, list[str]]:
    """Create mutually-exclusive groups for 1X2, totals, team totals and BTTS."""
    groups: dict[str, list[str]] = {
        "1x2": ["home_win", "draw", "away_win"],
        "btts": ["btts_yes", "btts_no"],
    }
    if all(key in markets for key in ("goals_0_1", "goals_2_3", "goals_4_plus")):
        groups["goal_bands"] = ["goals_0_1", "goals_2_3", "goals_4_plus"]
    exact_goals = [f"exact_goals_{value}" for value in range(6)] + ["exact_goals_6_plus"]
    if all(key in markets for key in exact_goals):
        groups["exact_goals"] = exact_goals
    win_margin = [
        "home_win_by_1", "home_win_by_2", "home_win_by_3_plus", "draw",
        "away_win_by_1", "away_win_by_2", "away_win_by_3_plus",
    ]
    if all(key in markets for key in win_margin):
        groups["win_margin"] = win_margin
    for token, opposite in (
        ("m0_5", "p0_5"), ("m1_5", "p1_5"), ("m2_5", "p2_5"),
        ("p0_5", "m0_5"), ("p1_5", "m1_5"), ("p2_5", "m2_5"),
    ):
        home_key = f"asian_home_{token}"
        away_key = f"asian_away_{opposite}"
        if home_key in markets and away_key in markets:
            groups[f"asian_handicap_home_{token}"] = [home_key, away_key]

    for key in sorted(markets):
        if key.startswith("over_") and key.endswith("_goals"):
            line = key.removeprefix("over_")
            under = f"under_{line}_goals"
            if under in markets:
                groups[f"total_{line}"] = [key, under]
        if key.startswith("home_over_") and key.endswith("_goals"):
            line = key.removeprefix("home_over_")
            under = f"home_under_{line}_goals"
            if under in markets:
                groups[f"home_total_{line}"] = [key, under]
        if key.startswith("away_over_") and key.endswith("_goals"):
            line = key.removeprefix("away_over_")
            under = f"away_under_{line}_goals"
            if under in markets:
                groups[f"away_total_{line}"] = [key, under]
    return groups


def compare_model_to_bookmaker(
    model_probabilities: Sequence[float],
    bookmaker_decimal_odds: Sequence[float],
    method: str = "power",
) -> dict[str, Any]:
    """Compare a model distribution with one complete bookmaker market.

    Expected value is per one unit staked at the supplied quote, before limits,
    commission, taxes or execution slippage. No staking recommendation is made.
    """
    model = _validated_probabilities(model_probabilities)
    if len(model) != len(bookmaker_decimal_odds):
        raise ValueError("Model probabilities and bookmaker selections must have equal lengths.")
    market = remove_overround(bookmaker_decimal_odds, method=method)
    selections = []
    for index, quote in enumerate(bookmaker_decimal_odds):
        odds = float(quote)
        fair_probability = market["fair_probabilities"][index]
        probability = model[index]
        selections.append({
            "model_probability": probability,
            "market_fair_probability": fair_probability,
            "probability_edge": probability - fair_probability,
            "bookmaker_decimal_odds": odds,
            "model_fair_decimal_odds": 1.0 / probability if probability > 0 else None,
            "expected_value_per_unit": probability * odds - 1.0,
        })
    return {
        "de_vig_method": method,
        "market_overround": market["overround"],
        "selections": selections,
        "notice": "Analytical comparison only; not a bet recommendation or guarantee.",
    }
