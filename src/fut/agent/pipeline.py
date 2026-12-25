"""Deterministic, auditable multi-agent analysis pipeline.

The current release uses specialist software agents around a statistical model.
It does not call an LLM or invent missing football evidence. LLM narration can
be layered on later without allowing a language model to alter probabilities.
"""
from __future__ import annotations

from math import isfinite
from typing import Any

from fut.model.odds import build_pricing_groups, price_probability_markets
from fut.model.poisson import predict_score_matrix


class DataQualityAgent:
    name = "data_quality"

    def run(self, home_team: str, away_team: str, home_xg: float, away_xg: float) -> dict[str, Any]:
        issues: list[str] = []
        if not home_team.strip() or not away_team.strip():
            issues.append("Both team names are required.")
        if home_team.strip().casefold() == away_team.strip().casefold():
            issues.append("Home and away teams must be different.")
        if not (isfinite(home_xg) and isfinite(away_xg)):
            issues.append("Expected-goal inputs must be finite numbers.")
        elif not (0 <= home_xg <= 8 and 0 <= away_xg <= 8):
            issues.append("Expected-goal inputs must be between 0 and 8.")
        issues.append(
            "Expected-goal inputs are analyst-supplied; no verified team form, xG feed, "
            "lineups, injuries, venue data or odds were loaded."
        )
        return {
            "agent": self.name,
            "status": "passed_with_limitations" if len(issues) == 1 else "blocked",
            "issues": issues,
            "publishable": False,
        }


class StatisticalModelAgent:
    name = "statistical_model"

    def run(self, home_xg: float, away_xg: float) -> dict[str, Any]:
        return {
            "agent": self.name,
            "output": predict_score_matrix(home_xg, away_xg),
        }


class IndependentCriticAgent:
    name = "independent_critic"

    def run(self, output: dict[str, Any]) -> dict[str, Any]:
        markets = output["markets"]
        issues: list[str] = []
        three_way = markets["home_win"] + markets["draw"] + markets["away_win"]
        if abs(three_way - 1.0) > 1e-8:
            issues.append("The 1X2 probability distribution does not sum to one.")
        if any(not isfinite(value) or value < 0 or value > 1 for value in markets.values()):
            issues.append("At least one derived market probability is invalid.")
        truncation = output["truncation_mass_removed"]
        if truncation > 0.01:
            issues.append(
                f"Score-grid truncation discarded {truncation:.2%} of raw probability mass."
            )
        return {
            "agent": self.name,
            "status": "rejected" if issues else "passed",
            "issues": issues,
        }


class ExplanationAgent:
    name = "evidence_explainer"

    def run(self, home_team: str, away_team: str, output: dict[str, Any]) -> list[str]:
        markets = output["markets"]
        leading = max(
            (("home", markets["home_win"]), ("draw", markets["draw"]), ("away", markets["away_win"])),
            key=lambda item: item[1],
        )
        top_score = output["top_scores"][0]
        return [
            f"The model's largest 1X2 probability is {leading[0]} at {leading[1]:.1%}.",
            f"The highest-probability exact score is {top_score['score']} at {top_score['probability']:.1%}.",
            f"Inputs were {output['expected_goals']['home']:.2f} home xG and "
            f"{output['expected_goals']['away']:.2f} away xG; these are assumptions, not verified team statistics.",
            f"This is a conditional mathematical baseline for {home_team} vs {away_team}, not a match recommendation.",
        ]


def run_analysis_pipeline(
    home_team: str, away_team: str, home_xg: float, away_xg: float
) -> dict[str, Any]:
    """Run quality, modelling, independent critique and explanation stages."""
    quality = DataQualityAgent().run(home_team, away_team, home_xg, away_xg)
    if quality["status"] == "blocked":
        raise ValueError(" ".join(quality["issues"]))

    model = StatisticalModelAgent().run(home_xg, away_xg)
    critic = IndependentCriticAgent().run(model["output"])
    if critic["status"] == "rejected":
        raise ValueError("Model output failed independent checks: " + " ".join(critic["issues"]))

    output = model["output"]
    pricing_markets = dict(output["markets"])
    non_draw_probability = (
        output["markets"]["home_win"] + output["markets"]["away_win"]
    )
    groups = build_pricing_groups(pricing_markets)
    if non_draw_probability > 0:
        pricing_markets["dnb_home"] = output["markets"]["home_win"] / non_draw_probability
        pricing_markets["dnb_away"] = output["markets"]["away_win"] / non_draw_probability
        groups["draw_no_bet"] = ["dnb_home", "dnb_away"]
    pricing = price_probability_markets(pricing_markets, groups, margin=0.05)

    score_probabilities = {
        f"{home_goals}-{away_goals}": probability
        for home_goals, row in enumerate(output["score_matrix"])
        for away_goals, probability in enumerate(row)
    }
    score_prices = price_probability_markets(
        score_probabilities,
        {"correct_score": list(score_probabilities)},
        margin=0.20,
    )
    pricing["correct_scores"] = {
        "target_margin": 0.20,
        "overround": score_prices["markets"]["correct_score"]["overround"],
        "selections": score_prices["markets"]["correct_score"]["selections"],
    }
    return {
        **output,
        "odds_maker": pricing,
        "teams": {"home": home_team, "away": away_team},
        "quality": {
            "status": "RESEARCH-ONLY — NOT PUBLISHABLE",
            "can_publish": False,
            "note": "No verified match evidence has been loaded. Do not treat this as a live match prediction.",
            "issues": quality["issues"],
            "critic_status": critic["status"],
            "critic_issues": critic["issues"],
        },
        "agent_trace": [
            {"agent": quality["agent"], "status": quality["status"]},
            {"agent": model["agent"], "status": "completed"},
            {"agent": critic["agent"], "status": critic["status"]},
            {"agent": "evidence_explainer", "status": "completed"},
        ],
        "explanation": ExplanationAgent().run(home_team, away_team, output),
    }
