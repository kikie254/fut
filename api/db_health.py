import json
import os
from http.server import BaseHTTPRequestHandler

import psycopg


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"status": "not_configured", "database": "postgresql"})
        try:
            with psycopg.connect(database_url, connect_timeout=5, options="-c statement_timeout=3000") as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT current_database(), current_timestamp")
                    database_name, checked_at = cur.fetchone()
                    cur.execute("""
                        SELECT count(*) FROM information_schema.tables
                        WHERE table_schema = 'public'
                          AND table_name = ANY(%s)
                    """, ([
                        "competitions", "teams", "fixtures", "source_snapshots",
                        "odds_snapshots", "forecasts", "forecast_settlements",
                        "model_runs", "data_quality_events"
                    ],))
                    present = cur.fetchone()[0]
            return self._send(200, {
                "status": "connected",
                "database": database_name,
                "checked_at": checked_at.isoformat(),
                "schema_tables_present": present,
                "schema_tables_expected": 9
            })
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Database health check failed. Connection details are intentionally not exposed."
            })

    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
