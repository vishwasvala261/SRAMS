"""Serves the React app: redirect to Vite in development, or the built `dist/` bundle."""

import os
import socket
from urllib.parse import urlparse

from flask import Blueprint, current_app, jsonify, redirect, request, send_from_directory

from ..config import PROJECT_ROOT

bp = Blueprint("web", __name__)
DIST_DIR = os.path.join(PROJECT_ROOT, "dist")


def _vite_is_running(origin: str) -> bool:
    parsed = urlparse(origin)
    host, port = parsed.hostname or "127.0.0.1", parsed.port or 5173
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.08)
        return sock.connect_ex((host, port)) == 0


@bp.get("/", defaults={"subpath": ""})
@bp.get("/<path:subpath>")
def serve_frontend(subpath: str):
    if subpath.startswith("api/"):
        return jsonify({"error": "Requested endpoint not found."}), 404

    origin = current_app.config["VITE_DEV_ORIGIN"]
    if _vite_is_running(origin):
        target = f"{origin}/{subpath}" if subpath else f"{origin}/"
        if request.query_string:
            target += "?" + request.query_string.decode("utf-8", errors="ignore")
        return redirect(target, code=302)

    if os.path.isdir(DIST_DIR):
        if subpath and os.path.isfile(os.path.join(DIST_DIR, subpath)):
            return send_from_directory(DIST_DIR, subpath)
        if os.path.isfile(os.path.join(DIST_DIR, "index.html")):
            response = send_from_directory(DIST_DIR, "index.html")
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
            return response

    return "The SRAMS web application is not available right now.", 503
