import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fut.agent.pipeline import run_analysis_pipeline  # noqa: E402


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
        if self.path not in ("/api/analyze", "/"):
            return self._send(404, {"detail": "Endpoint not found."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 8192:
                return self._send(413, {"detail": "Request body must be between 1 and 8192 bytes."})
            payload = json.loads(self.rfile.read(length))
            home = str(payload.get("home_team", "")).strip()
            away = str(payload.get("away_team", "")).strip()
            if not home or not away or len(home) > 80 or len(away) > 80:
                return self._send(422, {"detail": "Provide valid home and away team names (1–80 characters)."})
            if home.casefold() == away.casefold():
                return self._send(422, {"detail": "Home and away teams must be different."})
            home_xg = float(payload.get("home_xg"))
            away_xg = float(payload.get("away_xg"))
            output = run_analysis_pipeline(home, away, home_xg, away_xg)
            output["quality"]["note"] = "No verified match evidence was loaded. These probabilities are conditional on analyst-supplied xG assumptions and cannot be published as a live prediction."
            return self._send(200, output)
        except (ValueError, TypeError, json.JSONDecodeError):
            return self._send(422, {"detail": "Expected numeric xG inputs between 0 and 8."})
        except Exception:
            return self._send(500, {"detail": "Analysis service encountered an internal error."})

    def do_GET(self):
        if self.path not in ("/api/analyze", "/"):
            return self._send(404, {"detail": "Endpoint not found."})
        return self._send(200, {"service": "FUT analysis", "status": "ready", "model": "independent_poisson_baseline_v0"})
