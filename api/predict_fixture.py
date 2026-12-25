import hashlib
import json
import os
import sys
from pathlib import Path
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from http.server import BaseHTTPRequestHandler

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fut.fixture_forecast import estimate_fixture_expected_goals  # noqa: E402
from fut.model.odds import build_pricing_groups, price_probability_markets  # noqa: E402
from fut.model.poisson import predict_score_matrix  # noqa: E402


def _build_odds_maker(output):
    markets = dict(output["markets"])
    non_draw = markets["home_win"] + markets["away_win"]
    groups = build_pricing_groups(markets)
    if non_draw > 0:
        markets["dnb_home"] = markets["home_win"] / non_draw
        markets["dnb_away"] = markets["away_win"] / non_draw
        groups["draw_no_bet"] = ["dnb_home", "dnb_away"]
    priced = price_probability_markets(markets, groups, margin=0.05)

    scores = {
        f"{home}-{away}": probability
        for home, row in enumerate(output["score_matrix"])
        for away, probability in enumerate(row)
    }
    correct = price_probability_markets(
        scores, {"correct_score": list(scores)}, margin=0.20
    )["markets"]["correct_score"]
    priced["correct_scores"] = {
        "target_margin": 0.20,
        "overround": correct["overround"],
        "selections": correct["selections"],
    }
    return priced


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(
            payload,
            default=lambda value: value.isoformat()
            if isinstance(value, (date, datetime)) else str(value),
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 1024:
                return self._send(413, {"detail": "Provide a fixture ID in a small JSON request."})
            payload = json.loads(self.rfile.read(length))
            fixture_id = int(payload.get("fixture_id"))
            if fixture_id <= 0:
                raise ValueError("Fixture ID must be positive.")
        except (ValueError, TypeError, json.JSONDecodeError):
            return self._send(422, {"detail": "A valid positive fixture_id is required."})

        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"detail": "FUT database is not configured."})

        try:
            with psycopg.connect(
                database_url, connect_timeout=8, row_factory=dict_row,
                options="-c statement_timeout=10000",
            ) as conn:
                fixture = conn.execute(
                    """
                    SELECT f.id, f.competition_id, f.home_team_id, f.away_team_id,
                           f.kickoff_at, f.match_date, f.source_precision,
                           f.source_updated_at, f.updated_at AS last_synced_at, f.status,
                           c.name AS competition, c.provider_competition_id, c.season_label,
                           (SELECT max(ss.fetched_at) FROM source_snapshots ss
                            WHERE ss.provider = c.provider
                              AND ss.resource_type = 'competition_dataset'
                              AND ss.provider_record_id = c.season_label || '/' || c.provider_competition_id
                           ) AS source_fetched_at,
                           ht.name AS home_team, at.name AS away_team
                    FROM fixtures f
                    LEFT JOIN competitions c ON c.id = f.competition_id
                    JOIN teams ht ON ht.id = f.home_team_id
                    JOIN teams at ON at.id = f.away_team_id
                    WHERE f.id = %s
                    """,
                    (fixture_id,),
                ).fetchone()
                if not fixture:
                    return self._send(404, {"detail": "Fixture was not found."})

                if fixture["competition_id"] is None:
                    return self._send(409, {"detail": "Fixture is not linked to a competition model."})

                now = datetime.now(timezone.utc)
                kenya_today = datetime.now(ZoneInfo("Africa/Nairobi")).date()
                target_date = fixture["match_date"] or (
                    fixture["kickoff_at"].date() if fixture["kickoff_at"] else None
                )
                if not target_date:
                    return self._send(409, {"detail": "Fixture has no reliable match date."})
                if fixture["status"] not in ("SCHEDULED", "TIMED", "NOT_STARTED"):
                    return self._send(409, {"detail": "Only not-started scheduled fixtures can be analysed."})
                if fixture["kickoff_at"] is not None:
                    if fixture["kickoff_at"] <= now:
                        return self._send(409, {"detail": "Fixture has already started or is no longer pre-match."})
                elif target_date < kenya_today:
                    return self._send(409, {"detail": "Date-only fixture is in the past in Kenya time; no pre-match forecast was generated."})

                history = conn.execute(
                    """
                    SELECT
                      COALESCE(match_date, (kickoff_at AT TIME ZONE 'UTC')::date)::text AS match_date,
                      competition_id, home_team_id, away_team_id,
                      home_score, away_score
                    FROM fixtures
                    WHERE competition_id = %s
                      AND status = 'FINISHED'
                      AND home_score IS NOT NULL AND away_score IS NOT NULL
                      AND COALESCE(match_date, (kickoff_at AT TIME ZONE 'UTC')::date) < %s
                    ORDER BY COALESCE(match_date, (kickoff_at AT TIME ZONE 'UTC')::date) DESC
                    LIMIT 2000
                    """,
                    (fixture["competition_id"], target_date),
                ).fetchall()

                features = estimate_fixture_expected_goals(
                    fixture["home_team_id"],
                    fixture["away_team_id"],
                    fixture["competition_id"],
                    target_date.isoformat(),
                    history,
                )
                model = predict_score_matrix(features["home_xg"], features["away_xg"])
                odds_maker = _build_odds_maker(model)

                source_updated = fixture["last_synced_at"] or fixture["source_fetched_at"] or fixture["source_updated_at"]
                source_fresh = bool(
                    source_updated is not None
                    and (now - source_updated).total_seconds() <= 72 * 60 * 60
                )
                exact_kickoff = (
                    fixture["kickoff_at"] is not None
                    and fixture["source_precision"] == "timestamp"
                )
                preview_only = (
                    fixture["kickoff_at"] is None
                    and target_date == kenya_today
                    and features["sufficient_sample"]
                    and source_fresh
                    and model["truncation_mass_removed"] <= 0.01
                )
                publishable = (
                    features["sufficient_sample"]
                    and source_fresh
                    and exact_kickoff
                    and model["truncation_mass_removed"] <= 0.01
                )
                quality_status = (
                    "PUBLISHED" if publishable
                    else "PREVIEW_ONLY" if preview_only
                    else "RESEARCH_ONLY"
                )

                snapshot = {
                    "fixture_id": fixture["id"],
                    "competition": fixture["competition"],
                    "home_team": fixture["home_team"],
                    "away_team": fixture["away_team"],
                    "source_updated_at": source_updated.isoformat() if source_updated else None,
                    "source_precision": fixture["source_precision"],
                    "features": features,
                    "data_fresh": source_fresh,
                }
                probabilities = {
                    "markets": model["markets"],
                    "top_scores": model["top_scores"],
                    "expected_goals": model["expected_goals"],
                    "odds_maker": odds_maker,
                }
                forecast_id = None
                if publishable:
                    input_hash = hashlib.sha256(
                        json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8")
                    ).hexdigest()
                    inserted = conn.execute(
                        """
                        INSERT INTO forecasts
                          (fixture_id, model_name, model_version, as_of, kickoff_at,
                           input_hash, input_snapshot, probabilities, quality_status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (fixture_id, model_name, model_version, as_of) DO NOTHING
                        RETURNING id
                        """,
                        (
                            fixture["id"], "fut_form_elo_poisson", "0.2.0",
                            now, fixture["kickoff_at"], input_hash,
                            Jsonb(snapshot), Jsonb(probabilities), quality_status,
                        ),
                    ).fetchone()
                    if inserted:
                        forecast_id = inserted["id"]
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Fixture analysis failed. No substitute or fabricated data was used.",
            })

        limitations = []
        if not features["sufficient_sample"]:
            limitations.append("Insufficient prior competition/team history.")
        if not source_fresh:
            limitations.append("Fixture source update is missing or older than 72 hours.")
        if not exact_kickoff:
            limitations.append(
                "No verified UTC kickoff timestamp; this is a same-day preview only and is excluded from the immutable pre-match ledger."
            )
        if model["truncation_mass_removed"] > 0.01:
            limitations.append("Scoreline grid truncation exceeds the 1% quality threshold.")

        return self._send(200, {
            "status": "ok",
            "fixture": {
                "id": fixture["id"],
                "competition": fixture["competition"],
                "home_team": fixture["home_team"],
                "away_team": fixture["away_team"],
                "kickoff_at": fixture["kickoff_at"],
                "match_date": fixture["match_date"],
            },
            "model": model["model"],
            "model_version": "0.2.0",
            "expected_goals": model["expected_goals"],
            "markets": model["markets"],
            "top_scores": model["top_scores"],
            "odds_maker": odds_maker,
            "quality": {
                "status": quality_status,
                "can_publish": publishable,
                "can_preview": preview_only,
                "forecast_id": forecast_id,
                "features": features,
                "limitations": limitations,
            },
            "warning": "Statistical estimates, not guarantees. Model prices are not bookmaker quotes.",
        })
