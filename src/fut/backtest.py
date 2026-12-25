"""Leakage-aware rolling-form Elo/Poisson backtesting.

All fixtures on the same calendar date are forecast from the state at the start
of that date. Their results update the model only after every same-day forecast
has been produced.
"""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from itertools import groupby
from typing import Any, Iterable

from fut.evaluation import apply_temperature_scaling, evaluate_1x2, fit_temperature_scaling
from fut.model.dixon_coles import fit_rho, predict_score_matrix as predict_dixon_coles_score_matrix
from fut.model.elo import update_ratings
from fut.model.poisson import predict_score_matrix


@dataclass
class TeamState:
    home_for: deque[float] = field(default_factory=lambda: deque(maxlen=10))
    home_against: deque[float] = field(default_factory=lambda: deque(maxlen=10))
    away_for: deque[float] = field(default_factory=lambda: deque(maxlen=10))
    away_against: deque[float] = field(default_factory=lambda: deque(maxlen=10))


@dataclass
class LeagueState:
    home_goals: deque[float] = field(default_factory=lambda: deque(maxlen=200))
    away_goals: deque[float] = field(default_factory=lambda: deque(maxlen=200))
    outcomes: list[float] = field(default_factory=lambda: [9.0, 5.4, 5.6])


def _smoothed_mean(values: deque[float], prior: float, prior_count: int = 5) -> float:
    return (sum(values) + prior * prior_count) / (len(values) + prior_count)


def _outcome(home_goals: int, away_goals: int) -> int:
    return 0 if home_goals > away_goals else 1 if home_goals == away_goals else 2


def _period(match_date: str) -> str:
    if "2024-07-01" <= match_date <= "2025-06-30":
        return "validation_2024_25"
    if "2025-07-01" <= match_date <= "2026-06-30":
        return "test_2025_26"
    if match_date >= "2026-07-01":
        return "test_2026_27"
    return "warmup"


def run_chronological_backtest(matches: Iterable[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate a pre-match model on chronological finished-match records.

    Required fields: match_date (ISO date), competition_id, home_team_id,
    away_team_id, home_score, away_score. A stable fixture id is recommended.
    """
    rows = [row for row in matches if row.get("home_score") is not None and row.get("away_score") is not None]
    rows.sort(key=lambda row: (
        str(row["match_date"]), str(row.get("competition_key", row.get("competition_id", ""))), str(row.get("fixture_id", ""))
    ))
    if not rows:
        raise ValueError("No completed fixtures were supplied.")

    teams: dict[tuple[Any, Any], TeamState] = defaultdict(TeamState)
    ratings: dict[Any, float] = defaultdict(lambda: 1500.0)
    leagues: dict[Any, LeagueState] = defaultdict(LeagueState)
    scored: list[dict[str, Any]] = []

    for match_date, day_iter in groupby(rows, key=lambda row: str(row["match_date"])):
        day = list(day_iter)
        day_updates: list[dict[str, Any]] = []

        # Forecast all matches on this date before applying any same-day result.
        for match in day:
            competition = match.get("competition_key", match["competition_id"])
            home_id, away_id = match["home_team_id"], match["away_team_id"]
            home = teams[(competition, home_id)]
            away = teams[(competition, away_id)]
            league = leagues[competition]

            league_home = sum(league.home_goals) / len(league.home_goals) if league.home_goals else 1.45
            league_away = sum(league.away_goals) / len(league.away_goals) if league.away_goals else 1.15

            home_attack = _smoothed_mean(home.home_for, league_home)
            away_defence = _smoothed_mean(away.away_against, league_home)
            away_attack = _smoothed_mean(away.away_for, league_away)
            home_defence = _smoothed_mean(home.home_against, league_away)

            home_xg = home_attack * away_defence / max(league_home, 0.1)
            away_xg = away_attack * home_defence / max(league_away, 0.1)

            home_rating = ratings[home_id]
            away_rating = ratings[away_id]
            elo_difference = home_rating + 65.0 - away_rating
            elo_factor = 10.0 ** (elo_difference / 1600.0)
            home_xg *= elo_factor ** 0.5
            away_xg /= elo_factor ** 0.5
            home_xg = min(4.5, max(0.1, home_xg))
            away_xg = min(4.5, max(0.1, away_xg))

            forecast = predict_score_matrix(home_xg, away_xg)
            model_probs = [
                forecast["markets"]["home_win"],
                forecast["markets"]["draw"],
                forecast["markets"]["away_win"],
            ]
            prior = league.outcomes
            baseline_total = sum(prior)
            baseline_probs = [value / baseline_total for value in prior]

            actual_home, actual_away = int(match["home_score"]), int(match["away_score"])
            actual = _outcome(actual_home, actual_away)
            scored.append({
                "fixture_id": match.get("fixture_id"),
                "match_date": match_date,
                "competition_id": competition,
                "season_label": match.get("season_label"),
                "outcome": actual,
                "model_probs": model_probs,
                "baseline_probs": baseline_probs,
                "home_xg": home_xg,
                "away_xg": away_xg,
                "home_goals": actual_home,
                "away_goals": actual_away,
                "period": _period(match_date),
            })
            day_updates.append({
                "competition": competition,
                "home_id": home_id,
                "away_id": away_id,
                "home_goals": actual_home,
                "away_goals": actual_away,
            })

        # Update team, Elo and league state only after the entire date is forecast.
        for item in day_updates:
            competition = item["competition"]
            home = teams[(competition, item["home_id"])]
            away = teams[(competition, item["away_id"])]
            home_goals, away_goals = item["home_goals"], item["away_goals"]

            new_home, new_away = update_ratings(
                ratings[item["home_id"]], ratings[item["away_id"]], home_goals, away_goals
            )
            ratings[item["home_id"]], ratings[item["away_id"]] = new_home, new_away
            home.home_for.append(home_goals)
            home.home_against.append(away_goals)
            away.away_for.append(away_goals)
            away.away_against.append(home_goals)

            league = leagues[competition]
            league.home_goals.append(home_goals)
            league.away_goals.append(away_goals)
            league.outcomes[_outcome(home_goals, away_goals)] += 1.0

    metrics: dict[str, Any] = {}
    for period in ("validation_2024_25", "test_2025_26", "test_2026_27"):
        period_rows = [row for row in scored if row["period"] == period]
        if not period_rows:
            metrics[period] = {"sample_size": 0, "status": "no_data"}
            continue
        model = evaluate_1x2(
            [row["model_probs"] for row in period_rows],
            [row["outcome"] for row in period_rows],
        )
        baseline = evaluate_1x2(
            [row["baseline_probs"] for row in period_rows],
            [row["outcome"] for row in period_rows],
        )
        metrics[period] = {
            "sample_size": model["sample_size"],
            "model": model,
            "league_frequency_baseline": baseline,
            "log_loss_improvement": baseline["mean_log_loss"] - model["mean_log_loss"],
            "brier_improvement": baseline["mean_brier_score"] - model["mean_brier_score"],
            "coverage": 1.0,
        }

    validation_rows = [
        row for row in scored if row["period"] == "validation_2024_25"
    ]
    calibration_report: dict[str, Any]
    try:
        calibration_report = fit_temperature_scaling(
            [row["model_probs"] for row in validation_rows],
            [row["outcome"] for row in validation_rows],
            minimum_samples=100,
        )
        for period in ("test_2025_26", "test_2026_27"):
            test_rows = [row for row in scored if row["period"] == period]
            if not test_rows:
                continue
            calibrated = apply_temperature_scaling(
                [row["model_probs"] for row in test_rows],
                calibration_report["temperature"],
            )
            calibrated_metrics = evaluate_1x2(
                calibrated, [row["outcome"] for row in test_rows]
            )
            metrics[period]["validation_fitted_temperature"] = calibration_report["temperature"]
            metrics[period]["calibrated_model"] = calibrated_metrics
            metrics[period]["calibration_fit_split"] = "validation_2024_25"
    except ValueError as error:
        calibration_report = {
            "status": "not_fitted",
            "reason": str(error),
            "required_validation_samples": 100,
        }


    # Fit Dixon–Coles rho on warmup matches only; validation/test are untouched.
    challenger_report: dict[str, Any] = {
        "status": "insufficient_training_history",
        "required_warmup_matches": 100,
        "promotion_status": "not_promoted",
    }
    warmup_rows = [row for row in scored if row["period"] == "warmup"]
    try:
        challenger_fit = fit_rho(warmup_rows, minimum_samples=100)
        challenger_periods: dict[str, Any] = {}
        for period in ("validation_2024_25", "test_2025_26", "test_2026_27"):
            period_rows = [row for row in scored if row["period"] == period]
            if not period_rows:
                continue
            dc_probabilities: list[list[float]] = []
            for row in period_rows:
                matrix = predict_dixon_coles_score_matrix(
                    row["home_xg"], row["away_xg"], challenger_fit["rho"]
                )
                size = len(matrix)
                dc_probabilities.append([
                    sum(matrix[h][a] for h in range(size) for a in range(size) if h > a),
                    sum(matrix[h][h] for h in range(size)),
                    sum(matrix[h][a] for h in range(size) for a in range(size) if h < a),
                ])
            dc_metrics = evaluate_1x2(
                dc_probabilities, [row["outcome"] for row in period_rows]
            )
            incumbent_metrics = evaluate_1x2(
                [row["model_probs"] for row in period_rows],
                [row["outcome"] for row in period_rows],
            )
            challenger_periods[period] = {
                "sample_size": len(period_rows),
                "dixon_coles": dc_metrics,
                "independent_poisson": incumbent_metrics,
                "log_loss_improvement": incumbent_metrics["mean_log_loss"] - dc_metrics["mean_log_loss"],
                "brier_improvement": incumbent_metrics["mean_brier_score"] - dc_metrics["mean_brier_score"],
            }
        challenger_report = {
            "status": "evaluated_research_only",
            "fit": challenger_fit,
            "fit_split": "warmup_before_2024_07_01",
            "periods": challenger_periods,
            "promotion_status": "not_promoted_requires_validation_calibration_and_competition_review",
        }
    except ValueError as error:
        challenger_report = {
            "status": "not_evaluated",
            "reason": str(error),
            "required_warmup_matches": 100,
            "promotion_status": "not_promoted",
        }

    return {
        "model_name": "rolling_form_elo_poisson",
        "model_version": "0.2.0",
        "method": "Same-day grouped chronological simulation; rolling home/away goal form, Elo strength, Poisson scoreline probabilities and validation-only temperature calibration.",
        "warmup_matches": sum(row["period"] == "warmup" for row in scored),
        "validation_and_test_matches": sum(row["period"] != "warmup" for row in scored),
        "sample_forecasts": [
            {"fixture_id": row["fixture_id"], "match_date": row["match_date"], "model_probs": row["model_probs"]}
            for row in scored[:5]
        ],
        "metrics": metrics,
        "calibration": calibration_report,
        "dixon_coles_challenger": challenger_report,
        "limitations": [
            "Historical source contains results and fixtures, not xG, confirmed lineups, injuries or odds.",
            "Source local kickoff times have no reliable timezone; matches are grouped by calendar date.",
            "Temperature scaling is fitted on the 2024-25 validation split only when at least 100 validation forecasts exist; this is not evidence of market profitability.",
            "The model has not been compared with bookmaker closing probabilities.",
            "The 2026-27 test window is an ongoing-season snapshot and will change as results are added.",
        ],
    }
