import json
import os
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler

import psycopg
from psycopg.rows import dict_row


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"status": "not_configured"})
        try:
            with psycopg.connect(database_url, connect_timeout=5, row_factory=dict_row) as conn:
                row = conn.execute(
                    """
                    SELECT id, model_name, model_version, created_at, metrics
                    FROM model_runs
                    WHERE metrics->>'status' IS DISTINCT FROM 'invalid_partial_page_run'
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()
            if not row:
                return self._send(404, {"status": "no_evaluation"})
            payload = {
                "status": "ok",
                "model_run_id": row["id"],
                "model_name": row["model_name"],
                "model_version": row["model_version"],
                "created_at": row["created_at"].isoformat(),
                "report": row["metrics"],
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
        self.send_header("Cache-Control", "public, max-age=60, stale-while-revalidate=300")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
