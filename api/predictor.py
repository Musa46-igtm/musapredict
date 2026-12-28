"""Vercel entry point for the same Flask predictor used by local previews."""
from pathlib import Path
import sys
from urllib.parse import parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "artifacts" / "python-predictor"))

from app import app

ROUTES = {
    "healthz": "/health",
    "leagues": "/leagues",
    "teams": "/teams",
    "table": "/table",
    "team-news": "/team-news",
    "predict": "/predict",
}
original_wsgi = app.wsgi_app


def dispatch(environ, start_response):
    path = environ.get("PATH_INFO", "")
    endpoint = path.removeprefix("/api/") if path.startswith("/api/") else ""
    if endpoint not in ROUTES and path in {"/", "/api/predictor", "/predictor"}:
        endpoint = parse_qs(environ.get("QUERY_STRING", "")).get("musa_endpoint", [""])[0]
    if endpoint in ROUTES:
        environ = {**environ, "PATH_INFO": ROUTES[endpoint]}
    return original_wsgi(environ, start_response)


app.wsgi_app = dispatch
