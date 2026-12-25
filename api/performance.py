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


def build_live_settlement_report(rows):
    """Score only stored, settled pre-match forecasts, grouped by model version."""
    grouped = defaultdict(lambda: {"predictions": [], "outcomes": []})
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
            key = (row["model_name"], row["model_version"])
            grouped[key]["predictions"].append(triplet)
            grouped[key]["outcomes"].append(outcome)
        except (KeyError, TypeError, ValueError):
            invalid_rows += 1

    reports = []
    for (model_name, model_version), values in sorted(grouped.items()):
        metrics = evaluate_1x2(values["predictions"], values["outcomes"])
        reports.append({
            "model_name": model_name,
            "model_version": model_version,
            "metrics": metrics,
        })
    return {
        "settled_forecasts": sum(item["metrics"]["sample_size"] for item in reports),
        "invalid_settlement_rows_excluded": invalid_rows,
        "models": reports,
        "notice": "Live metrics include only immutable published pre-match forecasts with settled final scores. Preview-only analyses are excluded.",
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
                    SELECT fo.model_name, fo.model_version,
                           fo.probabilities->'markets' AS markets,
                           fs.actual_result
                    FROM forecast_settlements fs
                    JOIN forecasts fo ON fo.id = fs.forecast_id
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
