import hashlib
import hmac
import json
import os
import re
import unicodedata
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


BASE_URL = "https://api.football-data.org/v4"
COMPETITION_ALIASES = {
    "PL": "Premier League",
    "BL1": "Bundesliga",
    "PD": "La Liga",
    "SA": "Serie A",
    "FL1": "Ligue 1",
}


def normalize_name(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = value.lower()
    value = re.sub(r"\b(fc|afc|cf|sc|ac)\b", " ", value)
    return re.sub(r"[^a-z0-9]", "", value)


def season_label(start_date, end_date):
    if not start_date or not end_date:
        return None
    start_year = int(str(start_date)[:4])
    end_year = int(str(end_date)[:4])
    return f"{start_year}-{str(end_year)[-2:]}"


def provider_get(path, token):
    request = Request(
        BASE_URL + path,
        headers={"X-Auth-Token": token, "User-Agent": "FUT-Intelligence/0.2"},
    )
    with urlopen(request, timeout=15) as response:
        raw = response.read(2_000_000)
    return raw, json.loads(raw)


class handler(BaseHTTPRequestHandler):
    def _send(self, status, payload):
        body = json.dumps(payload, default=str).encode("utf-8")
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

        token = os.environ.get("FOOTBALL_DATA_API_TOKEN")
        database_url = os.environ.get("DATABASE_URL")
        if not token or not database_url:
            return self._send(503, {"detail": "Football-data.org token or database is not configured."})

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 2048:
                return self._send(413, {"detail": "Invalid request size."})
            body = json.loads(self.rfile.read(length))
            competition_code = str(body.get("competition", "")).upper()
            if not re.fullmatch(r"[A-Z0-9]{2,8}", competition_code):
                return self._send(422, {"detail": "Invalid competition code."})
        except (ValueError, TypeError, json.JSONDecodeError):
            return self._send(400, {"detail": "Invalid JSON request."})

        try:
            raw, payload = provider_get(
                "/competitions/" + competition_code + "/matches?status=SCHEDULED", token
            )
        except HTTPError as exc:
            return self._send(502, {
                "detail": "football-data.org rejected this competition request.",
                "provider_status": exc.code,
                "competition": competition_code,
            })
        except (URLError, TimeoutError, ValueError):
            return self._send(502, {"detail": "football-data.org is temporarily unavailable."})

        matches = payload.get("matches", [])
        retrieved_at = datetime.now(timezone.utc)
        source_hash = hashlib.sha256(raw).hexdigest()
        imported = skipped = finished = 0

        try:
            with psycopg.connect(
                database_url, connect_timeout=8, row_factory=dict_row
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT id, name FROM teams")
                    team_rows = cur.fetchall()
                    competition_cache = {}

                    def resolve_team(team_name, provider_team):
                        normalized = normalize_name(team_name)
                        matches_by_name = [
                            row for row in team_rows
                            if normalize_name(row["name"]) == normalized
                        ]
                        if len(matches_by_name) == 1:
                            return matches_by_name[0]["id"]
                        cur.execute(
                            """
                            INSERT INTO teams (provider, provider_team_id, name)
                            VALUES (%s, %s, %s)
                            ON CONFLICT (provider, provider_team_id)
                            DO UPDATE SET name = EXCLUDED.name
                            RETURNING id
                            """,
                            ("football-data.org", str(provider_team), team_name),
                        )
                        team_id = cur.fetchone()["id"]
                        team_rows.append({"id": team_id, "name": team_name})
                        return team_id

                    for item in matches:
                        utc_date = item.get("utcDate")
                        home = (item.get("homeTeam") or {}).get("name")
                        away = (item.get("awayTeam") or {}).get("name")
                        provider_id = item.get("id")
                        competition_name = (item.get("competition") or {}).get("name") or competition_code
                        season = item.get("season") or {}
                        label = season_label(season.get("startDate"), season.get("endDate"))
                        home_provider_id = (item.get("homeTeam") or {}).get("id")
                        away_provider_id = (item.get("awayTeam") or {}).get("id")
                        if not (utc_date and home and away and provider_id and label and home_provider_id and away_provider_id):
                            skipped += 1
                            continue
                        kickoff_at = datetime.fromisoformat(str(utc_date).replace("Z", "+00:00"))
                        if kickoff_at.tzinfo is None:
                            skipped += 1
                            continue
                        match_date = kickoff_at.astimezone(timezone.utc).date()
                        status = str(item.get("status") or "SCHEDULED")
                        score = (item.get("score") or {}).get("fullTime") or {}
                        home_score = score.get("home")
                        away_score = score.get("away")
                        if status != "FINISHED":
                            home_score = away_score = None

                        comparison_name = COMPETITION_ALIASES.get(competition_code, competition_name)
                        cache_key = (label, normalize_name(comparison_name))
                        if cache_key not in competition_cache:
                            cur.execute(
                                "SELECT id, name FROM competitions WHERE season_label = %s",
                                (label,),
                            )
                            comp_rows = cur.fetchall()
                            normalized_comp = normalize_name(comparison_name)
                            comp_matches = [
                                row for row in comp_rows
                                if normalized_comp == normalize_name(row["name"])
                                or normalized_comp.startswith(normalize_name(row["name"]))
                                or normalize_name(row["name"]).startswith(normalized_comp)
                            ]
                            if len(comp_matches) == 1:
                                competition_cache[cache_key] = comp_matches[0]["id"]
                            else:
                                cur.execute(
                                    """
                                    INSERT INTO competitions
                                      (provider, provider_competition_id, name, season_label)
                                    VALUES (%s, %s, %s, %s)
                                    ON CONFLICT (provider, provider_competition_id, season_label)
                                    DO UPDATE SET name = EXCLUDED.name
                                    RETURNING id
                                    """,
                                    ("football-data.org", competition_code, competition_name, label),
                                )
                                competition_cache[cache_key] = cur.fetchone()["id"]
                        competition_id = competition_cache[cache_key]

                        home_id = resolve_team(home, home_provider_id)
                        away_id = resolve_team(away, away_provider_id)
                        if home_id == away_id:
                            skipped += 1
                            continue

                        cur.execute(
                            """
                            INSERT INTO fixtures
                              (provider, provider_fixture_id, competition_id, home_team_id,
                               away_team_id, kickoff_at, match_date, source_timezone,
                               source_precision, status, home_score, away_score,
                               source_updated_at)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, 'UTC',
                                    'timestamp', %s, %s, %s, %s)
                            ON CONFLICT (provider, provider_fixture_id)
                            DO UPDATE SET
                              competition_id = EXCLUDED.competition_id,
                              home_team_id = EXCLUDED.home_team_id,
                              away_team_id = EXCLUDED.away_team_id,
                              kickoff_at = EXCLUDED.kickoff_at,
                              match_date = EXCLUDED.match_date,
                              source_timezone = 'UTC',
                              source_precision = 'timestamp',
                              status = EXCLUDED.status,
                              home_score = EXCLUDED.home_score,
                              away_score = EXCLUDED.away_score,
                              source_updated_at = EXCLUDED.source_updated_at,
                              updated_at = now()
                            """,
                            (
                                "football-data.org", str(provider_id), competition_id,
                                home_id, away_id, kickoff_at, match_date, status,
                                home_score, away_score, retrieved_at,
                            ),
                        )
                        imported += 1
                        finished += int(status == "FINISHED" and home_score is not None and away_score is not None)

                    cur.execute(
                        """
                        INSERT INTO source_snapshots
                          (provider, resource_type, provider_record_id, fetched_at,
                           payload_hash, payload, licence_reference, freshness_status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (provider, resource_type, payload_hash) DO NOTHING
                        """,
                        (
                            "football-data.org", "competition_fixtures", competition_code,
                            retrieved_at, source_hash, Jsonb(payload),
                            "football-data.org free-tier terms; provider attribution required",
                            "current",
                        ),
                    )

            return self._send(200, {
                "status": "imported",
                "provider": "football-data.org",
                "competition": competition_code,
                "imported_fixtures": imported,
                "finished_results": finished,
                "skipped_records": skipped,
                "source_hash": source_hash,
                "retrieved_at": retrieved_at.isoformat(),
                "note": "UTC kickoff timestamps are stored as supplied. Team/competition name matching is conservative; unmatched names remain provider-specific and may have insufficient history.",
            })
        except Exception:
            return self._send(503, {
                "detail": "Football-data.org import failed during database normalization.",
                "competition": competition_code,
            })
