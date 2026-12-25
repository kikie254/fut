import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from http.server import BaseHTTPRequestHandler

import psycopg
from psycopg.rows import dict_row

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fut.evaluation import evaluate_1x2  # noqa: E402


def _metric_rows(rows):
    return evaluate_1x2(
        [item["prediction"] for item in rows],
        [item["outcome"] for item in rows],
    )


def _calibration_gap(metrics):
    buckets = metrics["calibration_by_top_class_confidence"]
    total = sum(bucket["count"] for bucket in buckets)
    if not total:
        return None
    return sum(
        bucket["count"] * abs(bucket["mean_confidence"] - bucket["observed_accuracy"])
        for bucket in buckets
    ) / total


def _trend(rows):
    """Compare two non-overlapping recent blocks; never imply causation."""
    ordered = sorted(rows, key=lambda item: (str(item.get("settled_at") or ""), item.get("forecast_id", 0)))
    recent = ordered[-100:]
    previous = ordered[-200:-100]
    if len(recent) < 50 or len(previous) < 50:
        return {
            "status": "insufficient_history",
            "recent_sample_size": len(recent),
            "previous_sample_size": len(previous),
            "message": "At least 50 forecasts in each non-overlapping block are required for a drift comparison.",
        }
    recent_metrics = _metric_rows(recent)
    previous_metrics = _metric_rows(previous)
    delta = recent_metrics["mean_log_loss"] - previous_metrics["mean_log_loss"]
    relative_change = delta / max(previous_metrics["mean_log_loss"], 1e-12)
    if delta >= 0.05 and relative_change >= 0.10:
        status = "degradation_watch"
    elif delta <= -0.05 and relative_change <= -0.10:
        status = "improvement_signal"
    else:
        status = "no_material_change"
    return {
        "status": status,
        "recent_sample_size": len(recent),
        "previous_sample_size": len(previous),
        "recent_log_loss": recent_metrics["mean_log_loss"],
        "previous_log_loss": previous_metrics["mean_log_loss"],
        "log_loss_delta": delta,
        "relative_log_loss_change": relative_change,
        "message": "Heuristic monitoring signal, not a statistical significance test or automatic model promotion decision.",
    }


def build_live_settlement_report(rows):
    """Score published settled forecasts and surface competition slices and drift."""
    grouped = defaultdict(list)
    by_competition = defaultdict(list)
    invalid_rows = 0
    result_indexes = {"H": 0, "D": 1, "A": 2}

    for row in rows:
        try:
            probabilities = row["markets"]
            triplet = [
                float(probabilities["home_win"]),
                float(probabilities["draw"]),
                float(probabilities["away_win"]),
            ]
            outcome = result_indexes[row["actual_result"]]
            # Validate each record before aggregating, so one corrupt row cannot
            # make an entire model or competition report unavailable.
            evaluate_1x2([triplet], [outcome])
            item = {
                "prediction": triplet,
                "outcome": outcome,
                "settled_at": row.get("settled_at"),
                "forecast_id": row.get("forecast_id", 0),
            }
            key = (row["model_name"], row["model_version"])
            grouped[key].append(item)
            competition = row.get("competition_name") or "Competition not identified"
            by_competition[(key, competition)].append(item)
        except (KeyError, TypeError, ValueError, OverflowError):
            invalid_rows += 1

    reports = []
    for (model_name, model_version), values in sorted(grouped.items()):
        metrics = _metric_rows(values)
        competition_reports = []
        for (group_key, competition_name), competition_rows in sorted(by_competition.items()):
            if group_key != (model_name, model_version):
                continue
            competition_metrics = _metric_rows(competition_rows)
            sample_size = competition_metrics["sample_size"]
            excess_log_loss = competition_metrics["mean_log_loss"] - metrics["mean_log_loss"]
            diagnostic_status = (
                "insufficient_sample" if sample_size < 30
                else "review" if excess_log_loss >= 0.05 and competition_metrics["mean_log_loss"] >= metrics["mean_log_loss"] * 1.15
                else "within_model_range"
            )
            competition_reports.append({
                "competition": competition_name,
                "metrics": competition_metrics,
                "diagnostic_status": diagnostic_status,
                "log_loss_vs_model_average": excess_log_loss,
            })
        reports.append({
            "model_name": model_name,
            "model_version": model_version,
            "metrics": metrics,
            "calibration_gap": _calibration_gap(metrics),
            "trend": _trend(values),
            "competition_breakdown": competition_reports,
        })

    return {
        "settled_forecasts": sum(item["metrics"]["sample_size"] for item in reports),
        "invalid_settlement_rows_excluded": invalid_rows,
        "models": reports,
        "intelligence_rules": {
            "minimum_competition_sample": 30,
            "trend_block_size": 100,
            "minimum_trend_block_sample": 50,
            "degradation_threshold": "recent log loss at least 0.05 and 10% worse than preceding block",
            "promotion_policy": "No automatic promotion. A challenger must beat the incumbent on a later chronological holdout and pass calibration and sample-size checks.",
        },
        "notice": "Live metrics include only immutable published pre-match forecasts with settled final scores. Preview-only analyses are excluded. Competition slices with fewer than 30 samples are exploratory. Drift labels are heuristic monitoring signals, not proof of statistically significant change.",
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"status": "not_configured"})
        try:
            with psycopg.connect(database_url, connect_timeout=8, row_factory=dict_row,
                                 options="-c statement_timeout=10000") as conn:
                row = conn.execute(
                    """
                    SELECT id, model_name, model_version, created_at, metrics
                    FROM model_runs
                    WHERE metrics->>'status' IS DISTINCT FROM 'invalid_partial_page_run'
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()
                settled_rows = conn.execute(
                    """
                    SELECT fo.id AS forecast_id, fo.model_name, fo.model_version,
                           fo.probabilities->'markets' AS markets,
                           fs.actual_result, fs.settled_at,
                           c.name AS competition_name
                    FROM forecast_settlements fs
                    JOIN forecasts fo ON fo.id = fs.forecast_id
                    JOIN fixtures f ON f.id = fo.fixture_id
                    LEFT JOIN competitions c ON c.id = f.competition_id
                    WHERE fo.quality_status = 'PUBLISHED'
                    ORDER BY fs.settled_at ASC, fs.forecast_id ASC
                    """
                ).fetchall()

            live_report = build_live_settlement_report(settled_rows)
            backtest_report = row["metrics"] if row else {
                "warmup_matches": 0,
                "validation_and_test_matches": 0,
                "metrics": {},
                "limitations": ["No completed chronological backtest is available yet."],
            }
            if not row and not live_report["settled_forecasts"]:
                return self._send(404, {"status": "no_evaluation"})
            payload = {
                "status": "ok",
                "model_run_id": row["id"] if row else None,
                "model_name": row["model_name"] if row else "Live settled forecasts",
                "model_version": row["model_version"] if row else None,
                "created_at": row["created_at"].isoformat() if row else None,
                "report": backtest_report,
                "live_settled": live_report,
            }
            return self._send(200, payload)
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Performance data could not be retrieved."
            })

    def _send(self, status, payload):
        body = json.dumps(payload, default=lambda value: value.isoformat() if isinstance(value, (date, datetime)) else str(value)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
