import json
import os
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler

import psycopg
from psycopg.rows import dict_row


EXPECTED_OPENFOOTBALL_FEEDS = 9


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {
                "status": "not_configured",
                "message": "Data health requires the FUT PostgreSQL connection.",
            })

        try:
            with psycopg.connect(
                database_url,
                connect_timeout=5,
                row_factory=dict_row,
                options="-c statement_timeout=5000",
            ) as conn:
                rows = conn.execute(
                    """
                    SELECT
                        c.provider,
                        c.provider_competition_id AS competition_code,
                        c.name AS competition,
                        c.season_label AS season,
                        ss.last_fetched_at,
                        COUNT(f.id)::int AS fixtures,
                        COUNT(f.id) FILTER (WHERE f.status = 'FINISHED')::int AS finished_results,
                        COUNT(f.id) FILTER (
                            WHERE f.status IN ('SCHEDULED', 'TIMED', 'NOT_STARTED')
                        )::int AS scheduled_fixtures
                    FROM competitions c
                    LEFT JOIN (
                        SELECT provider, provider_record_id, MAX(fetched_at) AS last_fetched_at
                        FROM source_snapshots
                        WHERE resource_type = 'competition_dataset'
                        GROUP BY provider, provider_record_id
                    ) ss
                      ON ss.provider = c.provider
                     AND ss.provider_record_id = c.season_label || '/' || c.provider_competition_id
                    LEFT JOIN fixtures f ON f.competition_id = c.id
                    WHERE c.provider = 'openfootball'
                      AND c.season_label IN (
                        CASE WHEN EXTRACT(MONTH FROM (now() AT TIME ZONE 'UTC')) >= 7
                          THEN EXTRACT(YEAR FROM (now() AT TIME ZONE 'UTC'))::int::text || '-' ||
                               RIGHT((EXTRACT(YEAR FROM (now() AT TIME ZONE 'UTC'))::int + 1)::text, 2)
                          ELSE (EXTRACT(YEAR FROM (now() AT TIME ZONE 'UTC'))::int - 1)::text || '-' ||
                               RIGHT(EXTRACT(YEAR FROM (now() AT TIME ZONE 'UTC'))::int::text, 2)
                        END,
                        EXTRACT(YEAR FROM (now() AT TIME ZONE 'UTC'))::int::text
                      )
                    GROUP BY c.provider, c.provider_competition_id, c.name, c.season_label, ss.last_fetched_at
                    ORDER BY c.name
                    """
                ).fetchall()
                checked_at = conn.execute("SELECT now()").fetchone()["now"]

            competitions = []
            for row in rows:
                fetched = row["last_fetched_at"]
                age_hours = (
                    max(0.0, (checked_at - fetched).total_seconds() / 3600)
                    if fetched else None
                )
                freshness = (
                    "never_synced" if age_hours is None
                    else "fresh" if age_hours <= 36
                    else "delayed" if age_hours <= 72
                    else "stale"
                )
                competitions.append({
                    "provider": row["provider"],
                    "competition_code": row["competition_code"],
                    "competition": row["competition"],
                    "season": row["season"],
                    "last_fetched_at": fetched.isoformat() if fetched else None,
                    "age_hours": round(age_hours, 1) if age_hours is not None else None,
                    "freshness": freshness,
                    "fixtures": row["fixtures"],
                    "finished_results": row["finished_results"],
                    "scheduled_fixtures": row["scheduled_fixtures"],
                })

            fresh_count = sum(item["freshness"] == "fresh" for item in competitions)
            delayed_count = sum(item["freshness"] == "delayed" for item in competitions)
            stale_count = sum(item["freshness"] in ("stale", "never_synced") for item in competitions)
            status = (
                "healthy" if len(competitions) >= EXPECTED_OPENFOOTBALL_FEEDS
                and fresh_count == len(competitions)
                else "degraded" if competitions else "no_data"
            )
            return self._send(200, {
                "status": status,
                "checked_at": checked_at.isoformat(),
                "provider": "OpenFootball",
                "coverage": {
                    "configured_feeds": EXPECTED_OPENFOOTBALL_FEEDS,
                    "imported_feeds": len(competitions),
                    "fresh": fresh_count,
                    "delayed": delayed_count,
                    "stale_or_missing": stale_count,
                    "scope": "Nine configured datasets; this is not global football coverage.",
                },
                "totals": {
                    "fixtures": sum(item["fixtures"] for item in competitions),
                    "finished_results": sum(item["finished_results"] for item in competitions),
                    "scheduled_fixtures": sum(item["scheduled_fixtures"] for item in competitions),
                },
                "competitions": competitions,
                "freshness_policy": {
                    "fresh_hours": 36,
                    "delayed_hours": 72,
                    "stale_after_hours": 72,
                },
            })
        except Exception:
            return self._send(503, {
                "status": "unavailable",
                "message": "Data health could not be read. Database details are not exposed.",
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
