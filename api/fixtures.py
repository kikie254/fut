import json
import os
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen


BASE_URL = "https://api.football-data.org/v4"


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

    def _provider_get(self, path):
        token = os.environ.get("FOOTBALL_DATA_API_TOKEN")
        if not token:
            raise RuntimeError("provider_not_configured")
        request = Request(
            BASE_URL + path,
            headers={"X-Auth-Token": token, "User-Agent": "FUT-Intelligence/0.1"}
        )
        with urlopen(request, timeout=12) as response:
            return json.loads(response.read(1_500_000))

    def do_GET(self):
        query = parse_qs(urlparse(self.path).query)
        mode = query.get("mode", ["fixtures"])[0]
        if mode not in ("fixtures", "competitions"):
            return self._send(400, {"detail": "Mode must be fixtures or competitions."})
        try:
            if mode == "competitions":
                payload = self._provider_get("/competitions")
                competitions = [{
                    "code": item.get("code"),
                    "name": item.get("name"),
                    "area": (item.get("area") or {}).get("name"),
                    "plan": item.get("plan"),
                    "currentSeason": (item.get("currentSeason") or {}).get("startDate")
                } for item in payload.get("competitions", []) if item.get("code")]
                return self._send(200, {
                    "status": "ok",
                    "provider": "football-data.org",
                    "retrieved_at": datetime.now(timezone.utc).isoformat(),
                    "coverage_note": "Only competitions returned by your provider plan are available; this is not universal global coverage.",
                    "data": competitions
                })

            competition = query.get("competition", ["PL"])[0]
            if not competition.isalnum() or len(competition) > 8:
                return self._send(400, {"detail": "Invalid competition code."})
            payload = self._provider_get(
                "/competitions/" + competition + "/matches?status=SCHEDULED"
            )
            matches = []
            for item in payload.get("matches", []):
                matches.append({
                    "id": item.get("id"),
                    "utcDate": item.get("utcDate"),
                    "status": item.get("status"),
                    "competition": (item.get("competition") or {}).get("name"),
                    "homeTeam": (item.get("homeTeam") or {}).get("name"),
                    "awayTeam": (item.get("awayTeam") or {}).get("name"),
                    "matchday": item.get("matchday")
                })
            return self._send(200, {
                "status": "ok",
                "provider": "football-data.org",
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "competition": competition,
                "data": matches
            })
        except RuntimeError:
            return self._send(503, {
                "status": "provider_not_configured",
                "provider": "football-data.org",
                "message": "Add FOOTBALL_DATA_API_TOKEN in Vercel environment variables to enable this free-tier data connector.",
                "data": []
            })
        except HTTPError as exc:
            return self._send(502, {
                "status": "provider_error",
                "provider_status": exc.code,
                "message": "Football data provider rejected or could not fulfil the request."
            })
        except (URLError, TimeoutError, ValueError):
            return self._send(502, {
                "status": "provider_unavailable",
                "message": "Could not retrieve fresh football data. No cached or fabricated data was substituted."
            })
