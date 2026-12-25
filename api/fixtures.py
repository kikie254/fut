import json
import os
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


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

    def do_GET(self):
        token = os.environ.get("FOOTBALL_DATA_API_TOKEN")
        if not token:
            return self._send(503, {
                "status": "provider_not_configured",
                "provider": "football-data.org",
                "message": "Add FOOTBALL_DATA_API_TOKEN in Vercel environment variables to enable this free-tier data connector.",
                "data": []
            })
        competition = self.path.split("competition=", 1)[1].split("&", 1)[0] if "competition=" in self.path else "PL"
        if not competition.isalnum() or len(competition) > 8:
            return self._send(400, {"detail": "Invalid competition code."})
        url = "https://api.football-data.org/v4/competitions/" + competition + "/matches?status=SCHEDULED"
        request = Request(url, headers={"X-Auth-Token": token, "User-Agent": "FUT-Intelligence/0.1"})
        try:
            with urlopen(request, timeout=12) as response:
                payload = json.loads(response.read(1_500_000))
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
                "retrieved_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
                "competition": competition,
                "data": matches
            })
        except HTTPError as exc:
            return self._send(502, {"status": "provider_error", "provider_status": exc.code, "message": "Football data provider rejected or could not fulfil the request."})
        except (URLError, TimeoutError, ValueError):
            return self._send(502, {"status": "provider_unavailable", "message": "Could not retrieve fresh fixtures. No cached or fabricated fixtures were substituted."})
