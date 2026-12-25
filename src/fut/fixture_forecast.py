"""Leakage-aware fixture-specific expected-goal estimation from FUT results."""
from __future__ import annotations

from collections import defaultdict, deque
from datetime import date
from typing import Any, Iterable

from fut.model.elo import update_ratings


def _smoothed_mean(values: deque[float], prior: float, prior_count: int = 5) -> float:
    return (sum(values) + prior * prior_count) / (len(values) + prior_count)


def estimate_fixture_expected_goals(
    home_team_id: int,
    away_team_id: int,
    competition_id: int,
    target_date: str,
    history: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Estimate both sides' goals using only completed matches before target_date.

    Matches on the target calendar date are excluded even when a kickoff time is
    present. This conservative rule prevents same-day result leakage when source
    timestamps are incomplete or inconsistent.
    """
    target = date.fromisoformat(target_date)
    if home_team_id == away_team_id:
        raise ValueError("Home and away teams must be different.")

    states: dict[int, dict[str, deque[float]]] = defaultdict(lambda: {
        "home_for": deque(maxlen=10),
        "home_against": deque(maxlen=10),
        "away_for": deque(maxlen=10),
        "away_against": deque(maxlen=10),
    })
    ratings: dict[int, float] = defaultdict(lambda: 1500.0)
    league_home: deque[float] = deque(maxlen=200)
    league_away: deque[float] = deque(maxlen=200)

    eligible = []
    for match in history:
        if match.get("home_score") is None or match.get("away_score") is None:
            continue
        if int(match["competition_id"]) != int(competition_id):
            continue
        match_date = date.fromisoformat(str(match["match_date"])[:10])
        if match_date < target:
            eligible.append((match_date, match))

    eligible.sort(key=lambda item: item[0])
    for _, match in eligible:
        h_id, a_id = int(match["home_team_id"]), int(match["away_team_id"])
        h_goals, a_goals = int(match["home_score"]), int(match["away_score"])
        if h_goals < 0 or a_goals < 0:
            continue

        new_home, new_away = update_ratings(
            ratings[h_id], ratings[a_id], h_goals, a_goals
        )
        ratings[h_id], ratings[a_id] = new_home, new_away
        states[h_id]["home_for"].append(float(h_goals))
        states[h_id]["home_against"].append(float(a_goals))
        states[a_id]["away_for"].append(float(a_goals))
        states[a_id]["away_against"].append(float(h_goals))
        league_home.append(float(h_goals))
        league_away.append(float(a_goals))

    home_average = sum(league_home) / len(league_home) if league_home else 1.45
    away_average = sum(league_away) / len(league_away) if league_away else 1.15
    home_state = states[int(home_team_id)]
    away_state = states[int(away_team_id)]

    home_attack = _smoothed_mean(home_state["home_for"], home_average)
    away_defence = _smoothed_mean(away_state["away_against"], home_average)
    away_attack = _smoothed_mean(away_state["away_for"], away_average)
    home_defence = _smoothed_mean(home_state["home_against"], away_average)

    home_xg = home_attack * away_defence / max(home_average, 0.1)
    away_xg = away_attack * home_defence / max(away_average, 0.1)

    elo_difference = ratings[int(home_team_id)] + 65.0 - ratings[int(away_team_id)]
    elo_factor = 10.0 ** (elo_difference / 1600.0)
    home_xg *= elo_factor ** 0.5
    away_xg /= elo_factor ** 0.5
    home_xg = min(4.5, max(0.1, home_xg))
    away_xg = min(4.5, max(0.1, away_xg))

    return {
        "home_xg": home_xg,
        "away_xg": away_xg,
        "history_matches": len(eligible),
        "home_team_home_matches": len(home_state["home_for"]),
        "away_team_away_matches": len(away_state["away_for"]),
        "home_elo": ratings[int(home_team_id)],
        "away_elo": ratings[int(away_team_id)],
        "league_home_goal_average": home_average,
        "league_away_goal_average": away_average,
        "target_date": target.isoformat(),
        "leakage_policy": "Only completed matches with match_date strictly before target_date.",
        "sufficient_sample": (
            len(eligible) >= 30
            and len(home_state["home_for"]) >= 5
            and len(away_state["away_for"]) >= 5
        ),
    }
