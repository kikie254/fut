import json
import re
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen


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
        self.send_header("Cache-Control", "public, max-age=300, stale-while-revalidate=600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        season = query.get("season", ["2026-27"])[0]
        league = query.get("league", ["en.1.json"])[0]
        if not re.fullmatch(r"20\d{2}(?:-\d{2})?", season):
            return self._send(400, {"detail": "Season must look like 2026 or 2026-27."})
        if league not in ALLOWED_LEAGUES:
            return self._send(400, {"detail": "Unsupported league code."})

        source_url = (
            "https://raw.githubusercontent.com/openfootball/football.json/master/"
            + season + "/" + league
        )
        request = Request(source_url, headers={"User-Agent": "FUT-Intelligence/0.1"})
        try:
            with urlopen(request, timeout=12) as response:
                raw = response.read(2_000_000)
            payload = json.loads(raw)
            matches = []
            for index, item in enumerate(payload.get("matches", [])):
                score = extract_full_time_score(item)
                valid_score = score is not None
                matches.append({
                    "id": f"{season}:{league}:{index}",
                    "date": item.get("date"),
                    "sourceLocalTime": item.get("time"),
                    "round": item.get("round"),
                    "homeTeam": item.get("team1"),
                    "awayTeam": item.get("team2"),
                    "homeScore": score[0] if valid_score else None,
                    "awayScore": score[1] if valid_score else None,
                    "status": "FINISHED" if valid_score else "SCHEDULED"
                })
            return self._send(200, {
                "status": "ok",
                "provider": "OpenFootball",
                "licence": "CC0-1.0",
                "source_url": source_url,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "season": season,
                "league": league,
                "competition": ALLOWED_LEAGUES[league],
                "coverage_note": "Open results and fixture data only. No xG, lineups, injuries or bookmaker odds are included.",
                "data": matches
            })
        except HTTPError as exc:
            return self._send(502, {
                "status": "source_unavailable",
                "source_status": exc.code,
                "message": "The requested open dataset is not available for this season and league."
            })
        except (URLError, TimeoutError, ValueError):
            return self._send(502, {
                "status": "source_unavailable",
                "message": "Could not retrieve the open dataset. No substitute data was fabricated."
            })
