"""Flask server: serves the single-page app and a JSON API.

The same page also runs as a static site (GitHub Pages); there the browser
does the calculation with web/calculator.js. Both use data/emission_factors.json.
"""

import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from navigator import ValidationError, calculate, load_data

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
DATA_DIR = ROOT / "data"

app = Flask(__name__, static_folder=None)
app.json.sort_keys = False
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
DATA = load_data()


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    return resp


@app.get("/")
def index():
    return send_from_directory(WEB_DIR, "index.html")


@app.get("/data/emission_factors.json")
def factors_file():
    return send_from_directory(DATA_DIR, "emission_factors.json")


@app.get("/api/factors")
def factors():
    return jsonify(DATA)


@app.get("/api/health")
def health():
    return jsonify(status="ok", data_version=DATA["version"])


@app.post("/api/calculate")
def api_calculate():
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify(error="Send a JSON object of inputs with Content-Type: application/json."), 400
    try:
        return jsonify(calculate(payload, DATA))
    except ValidationError as exc:
        return jsonify(error="Invalid input.", fields=exc.errors), 400


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="Request body too large."), 413


@app.get("/<path:filename>")
def static_files(filename):
    return send_from_directory(WEB_DIR, filename)


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
