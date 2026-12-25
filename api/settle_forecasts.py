"""Idempotently settle published forecasts when verified fixture results arrive.

This endpoint is intended for a protected scheduled job. It never settles
preview-only forecasts because those are not stored in the forecasts ledger.
"""
import json
import os
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler

import psycopg


def result_code(home_score, away_score):
    """Map a final score to the canonical 1X2 settlement outcome."""
    if home_score > away_score:
        return "H"
    if home_score == away_score:
        return "D"
    return "A"


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        expected = os.environ.get("CRON_SECRET")
        supplied = self.headers.get("Authorization", "")
        if not expected or supplied != f"Bearer {expected}":
            return self._send(401, {"status": "unauthorized"})

        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"status": "not_configured"})

        try:
            with psycopg.connect(
                database_url,
                connect_timeout=8,
                options="-c statement_timeout=10000",
            ) as conn:
                rows = conn.execute(
                    """
                    INSERT INTO forecast_settlements
                      (forecast_id, actual_home_score, actual_away_score, actual_result)
                    SELECT
                      fo.id,
                      f.home_score,
                      f.away_score,
                      CASE
                        WHEN f.home_score > f.away_score THEN 'H'
                        WHEN f.home_score = f.away_score THEN 'D'
                        ELSE 'A'
                      END
                    FROM forecasts fo
                    JOIN fixtures f ON f.id = fo.fixture_id
                    WHERE f.status = 'FINISHED'
                      AND f.home_score IS NOT NULL
                      AND f.away_score IS NOT NULL
                      AND fo.kickoff_at <= now()
                      AND fo.quality_status = 'PUBLISHED'
                    ON CONFLICT (forecast_id) DO UPDATE
                    SET actual_home_score = EXCLUDED.actual_home_score,
                        actual_away_score = EXCLUDED.actual_away_score,
                        actual_result = EXCLUDED.actual_result,
                        settled_at = now()
                    WHERE forecast_settlements.actual_home_score IS DISTINCT FROM EXCLUDED.actual_home_score
                       OR forecast_settlements.actual_away_score IS DISTINCT FROM EXCLUDED.actual_away_score
                       OR forecast_settlements.actual_result IS DISTINCT FROM EXCLUDED.actual_result
                    RETURNING forecast_id
                    """
                ).fetchall()
                settled_count = len(rows)
            return self._send(200, {
                "status": "ok",
                "new_or_corrected_settlements": settled_count,
                "message": "Only published pre-match forecasts with finished source results are settled.",
            })
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Forecast settlement failed. Database details are not exposed.",
            })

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
