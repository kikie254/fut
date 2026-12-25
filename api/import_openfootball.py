import hashlib
import hmac
import json
import os
import re
from datetime import date, datetime, time as time_of_day, timezone
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import psycopg
from psycopg.types.json import Jsonb


def extract_full_time_score(match):
    raw_score = match.get("score")
    if isinstance(raw_score, dict):
        score = raw_score.get("ft")
    elif isinstance(raw_score, list):
        # OpenFootball also encodes a final score directly as [home, away]
        # when no half-time score is available.
        score = raw_score
    else:
        score = None
    if (
        isinstance(score, list) and len(score) == 2
        and all(type(value) is int and value >= 0 for value in score)
    ):
        return score
    return None


ALLOWED_LEAGUES = {
    "br.1.json": "Brazil · Série A",
    "de.1.json": "Germany · Bundesliga",
    "en.1.json": "England · Premier League",
    "en.2.json": "England · Championship",
    "es.1.json": "Spain · La Liga",
    "fr.1.json": "France · Ligue 1",
    "it.1.json": "Italy · Serie A",
    "nl.1.json": "Netherlands · Eredivisie",
    "pt.1.json": "Portugal · Primeira Liga",
}


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        expected = os.environ.get("FUT_ADMIN_SECRET", "")
        supplied = self.headers.get("Authorization", "")
        if not expected or not hmac.compare_digest(supplied, "Bearer " + expected):
            return self._send(401, {"detail": "Unauthorized."})

        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            return self._send(503, {"detail": "Database is not configured."})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 4096:
                return self._send(413, {"detail": "Request body must be between 1 and 4096 bytes."})
            body = json.loads(self.rfile.read(length))
            season = str(body.get("season", "2026-27"))
            league = str(body.get("league", "en.1.json"))
            if not re.fullmatch(r"20\d{2}(?:-\d{2})?", season):
                return self._send(422, {"detail": "Invalid season format."})
            if league not in ALLOWED_LEAGUES:
                return self._send(422, {"detail": "Unsupported league code."})
        except (ValueError, TypeError, json.JSONDecodeError):
            return self._send(400, {"detail": "Invalid JSON request."})

        source_url = (
            "https://raw.githubusercontent.com/openfootball/football.json/master/"
            + season + "/" + league
        )
        try:
            request = Request(source_url, headers={"User-Agent": "FUT-Intelligence/0.1"})
            with urlopen(request, timeout=15) as response:
                raw = response.read(2_000_000)
            payload = json.loads(raw)
        except HTTPError as exc:
            return self._send(502, {"detail": "Open dataset request failed.", "source_status": exc.code})
        except (URLError, TimeoutError, ValueError):
            return self._send(502, {"detail": "Open dataset is unavailable; no substitute data was used."})

        competition_name = payload.get("name") or ALLOWED_LEAGUES[league]
        source_hash = hashlib.sha256(raw).hexdigest()
        retrieved_at = datetime.now(timezone.utc)
        imported = finished = skipped = 0

        try:
            with psycopg.connect(database_url, connect_timeout=8) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """INSERT INTO competitions
                           (provider, provider_competition_id, name, season_label)
                           VALUES (%s, %s, %s, %s)
                           ON CONFLICT (provider, provider_competition_id, season_label)
                           DO UPDATE SET name = EXCLUDED.name
                           RETURNING id""",
                        ("openfootball", league, competition_name, season)
                    )
                    competition_id = cur.fetchone()[0]

                    cur.execute(
                        """INSERT INTO source_snapshots
                           (provider, resource_type, provider_record_id, fetched_at,
                            payload_hash, payload, licence_reference, freshness_status)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                           ON CONFLICT (provider, resource_type, payload_hash) DO NOTHING""",
                        ("openfootball", "competition_dataset", season + "/" + league,
                         retrieved_at, source_hash, Jsonb(payload),
                         "CC0-1.0: https://github.com/openfootball/football.json", "current")
                    )

                    for index, match in enumerate(payload.get("matches", [])):
                        home_name = str(match.get("team1") or "").strip()
                        away_name = str(match.get("team2") or "").strip()
                        try:
                            match_date = date.fromisoformat(str(match.get("date")))
                        except ValueError:
                            skipped += 1
                            continue
                        if not home_name or not away_name or home_name.casefold() == away_name.casefold():
                            skipped += 1
                            continue

                        source_local_time = None
                        raw_time = match.get("time")
                        if isinstance(raw_time, str):
                            try:
                                source_local_time = time_of_day.fromisoformat(raw_time)
                            except ValueError:
                                source_local_time = None
                        source_precision = "local_time" if source_local_time else "date"

                        score = extract_full_time_score(match)
                        has_score = score is not None
                        status = "FINISHED" if has_score else "SCHEDULED"

                        team_ids = []
                        for name in (home_name, away_name):
                            cur.execute(
                                """INSERT INTO teams (provider, provider_team_id, name)
                                   VALUES (%s, %s, %s)
                                   ON CONFLICT (provider, provider_team_id)
                                   DO UPDATE SET name = EXCLUDED.name
                                   RETURNING id""",
                                ("openfootball", ALLOWED_LEAGUES[league].split(" · ")[0].casefold() + ":" + name.casefold(), name)
                            )
                            team_ids.append(cur.fetchone()[0])

                        stable_key = hashlib.sha256(
                            f"{season}|{league}|{match_date.isoformat()}|{home_name.casefold()}|{away_name.casefold()}".encode("utf-8")
                        ).hexdigest()[:24]
                        provider_fixture_id = f"{season}:{league}:{stable_key}"
                        # Migrate rows created by the earlier index-based importer so the
                        # first scheduled sync does not duplicate the existing history.
                        cur.execute(
                            """UPDATE fixtures
                               SET provider_fixture_id = %s, updated_at = now()
                               WHERE id = (
                                 SELECT id FROM fixtures
                                 WHERE provider = %s AND competition_id = %s
                                   AND home_team_id = %s AND away_team_id = %s
                                   AND match_date = %s AND provider_fixture_id <> %s
                                 ORDER BY id LIMIT 1
                               )
                               AND NOT EXISTS (
                                 SELECT 1 FROM fixtures
                                 WHERE provider = %s AND provider_fixture_id = %s
                               )""",
                            (provider_fixture_id, "openfootball", competition_id,
                             team_ids[0], team_ids[1], match_date, provider_fixture_id,
                             "openfootball", provider_fixture_id)
                        )
                        cur.execute(
                            """INSERT INTO fixtures
                               (provider, provider_fixture_id, competition_id, home_team_id,
                                away_team_id, match_date, source_local_time, source_timezone,
                                source_precision, status, home_score, away_score, source_updated_at)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, %s, %s, %s, %s, %s)
                               ON CONFLICT (provider, provider_fixture_id)
                               DO UPDATE SET
                                 competition_id = EXCLUDED.competition_id,
                                 home_team_id = EXCLUDED.home_team_id,
                                 away_team_id = EXCLUDED.away_team_id,
                                 match_date = EXCLUDED.match_date,
                                 source_local_time = EXCLUDED.source_local_time,
                                 source_timezone = NULL,
                                 source_precision = EXCLUDED.source_precision,
                                 status = CASE
                                   WHEN fixtures.status = 'FINISHED' AND EXCLUDED.status <> 'FINISHED'
                                   THEN fixtures.status ELSE EXCLUDED.status END,
                                 home_score = CASE
                                   WHEN fixtures.status = 'FINISHED' AND EXCLUDED.status <> 'FINISHED'
                                   THEN fixtures.home_score ELSE EXCLUDED.home_score END,
                                 away_score = CASE
                                   WHEN fixtures.status = 'FINISHED' AND EXCLUDED.status <> 'FINISHED'
                                   THEN fixtures.away_score ELSE EXCLUDED.away_score END,
                                 source_updated_at = EXCLUDED.source_updated_at,
                                 updated_at = now()
                               RETURNING id""",
                            ("openfootball", provider_fixture_id, competition_id,
                             team_ids[0], team_ids[1], match_date, source_local_time, source_precision, status,
                             score[0] if has_score else None,
                             score[1] if has_score else None, retrieved_at)
                        )
                        cur.fetchone()
                        imported += 1
                        finished += int(has_score)

            return self._send(200, {
                "status": "imported",
                "provider": "OpenFootball",
                "licence": "CC0-1.0",
                "competition": competition_name,
                "season": season,
                "imported_fixtures": imported,
                "finished_results": finished,
                "skipped_records": skipped,
                "source_hash": source_hash,
                "retrieved_at": retrieved_at.isoformat(),
                "note": "Source local times are stored separately without timezone conversion; no UTC kickoff is fabricated."
            })
        except Exception as exc:
            # Log the database error for operator diagnostics without ever logging
            # DATABASE_URL, authorization headers, or source credentials.
            print(f"FUT import database error: {type(exc).__name__}: {exc}")
            return self._send(500, {
                "detail": "Database import failed. No connection details or source credentials were exposed."
            })

    def do_GET(self):
        return self._send(405, {"detail": "Use POST to import an open dataset."})
