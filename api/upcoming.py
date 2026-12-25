import json
import os
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import parse_qs, urlparse
from http.server import BaseHTTPRequestHandler

import psycopg
from psycopg.rows import dict_row


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(
            payload,
            default=lambda value: value.isoformat()
            if isinstance(value, (date, datetime)) else str(value),
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=60, stale-while-revalidate=180")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        requested_date = query.get("date", [None])[0]
        if requested_date:
            try:
                selected_date = date.fromisoformat(requested_date)
                if selected_date.isoformat() != requested_date:
                    raise ValueError
            except ValueError:
                return self._send(400, {"status": "invalid_date", "message": "Date must use YYYY-MM-DD format."})
        else:
            selected_date = datetime.now(ZoneInfo("Africa/Nairobi")).date()

        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {
                "status": "not_configured",
                "message": "Upcoming fixtures require the FUT database connection.",
            })
        try:
            with psycopg.connect(
                database_url, connect_timeout=5, row_factory=dict_row,
                options="-c statement_timeout=5000",
            ) as conn:
                rows = conn.execute(
                    """
                    SELECT
                      f.id, f.kickoff_at, f.match_date, f.source_local_time, f.source_precision,
                      f.source_updated_at, f.status,
                      f.home_score, f.away_score,
                      c.name AS competition,
                      ht.name AS home_team, at.name AS away_team
                    FROM fixtures f
                    LEFT JOIN competitions c ON c.id = f.competition_id
                    JOIN teams ht ON ht.id = f.home_team_id
                    JOIN teams at ON at.id = f.away_team_id
                    WHERE (
                      (f.kickoff_at IS NOT NULL AND (f.kickoff_at AT TIME ZONE 'Africa/Nairobi')::date = %s)
                      OR (f.kickoff_at IS NULL AND f.match_date = %s)
                    )
                    ORDER BY COALESCE(f.kickoff_at, f.match_date::timestamp) ASC,
                             c.name ASC, ht.name ASC
                    LIMIT 500
                    """,
                    (selected_date, selected_date),
                ).fetchall()
            return self._send(200, {
                "status": "ok",
                "provider_scope": "FUT database; imported open fixture sources",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "date": selected_date.isoformat(),
                "timezone": "Africa/Nairobi",
                "count": len(rows),
                "data": rows,
                "notice": "Date-only fixtures have no verified kickoff time and are not eligible for immutable timestamped forecasts.",
            })
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Upcoming fixtures could not be retrieved from the database.",
            })
