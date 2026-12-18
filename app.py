"""
botyaraemoji — Flask emoji picker
Main application server
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from emoji_search import (
    DEFAULT_LIMIT,
    MAX_LIMIT,
    MAX_QUERY_LENGTH,
    SUPPORTED_LANGS,
    get_search_index,
)
from emojis import EMOJI_DATA

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
SETTINGS_FILE = DATA_DIR / "settings.json"

# Settings are tiny; anything bigger is a client bug or an attack.
MAX_SETTINGS_BYTES = 16 * 1024
MAX_RECENT = 64
MAX_CLIENTS = 2000

THEMES = (
    "mocha", "macchiato", "frappe", "latte",
    "nord-dark", "nord-light", "dracula", "rosepine",
)
_ACCENT_RE = re.compile(r"^[a-z][a-z-]{0,19}$")
_IPV4_RE = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")

# Only trust X-Forwarded-* / X-Real-IP when the app really runs behind a proxy,
# otherwise any client can read and overwrite someone else's settings.
TRUST_PROXY = os.environ.get("BOTYARA_TRUST_PROXY", "").strip().lower() in {
    "1", "true", "yes", "on",
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_SETTINGS_BYTES
# Flask >= 2.3 replaced the JSON_AS_ASCII config flag with this attribute;
# without it Cyrillic and emojis are escaped to \uXXXX in every response.
app.json.ensure_ascii = False
app.json.sort_keys = False

_settings_lock = threading.Lock()
_search = None
_search_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Settings storage
# ---------------------------------------------------------------------------
def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _empty_settings_file() -> None:
    if not SETTINGS_FILE.exists():
        SETTINGS_FILE.write_text("{}\n", encoding="utf-8")


def load_all_settings() -> dict:
    try:
        payload = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, UnicodeDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def save_all_settings(data: dict) -> None:
    """Write atomically: a crash mid-write must not truncate the settings."""
    ensure_data_dir()
    fd, tmp_name = tempfile.mkstemp(dir=DATA_DIR, prefix=".settings-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, SETTINGS_FILE)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def get_client_ip() -> str:
    if TRUST_PROXY:
        forwarded = request.headers.get("X-Forwarded-For", "")
        candidate = forwarded.split(",")[0].strip()
        if not candidate:
            candidate = request.headers.get("X-Real-IP", "").strip()
        if candidate:
            return candidate[:64]
    return request.remote_addr or "127.0.0.1"


def validate_settings(payload) -> tuple[dict, str | None]:
    """Whitelist and clamp the client payload. Returns (data, error)."""
    if not isinstance(payload, dict):
        return {}, "Expected a JSON object"

    clean: dict = {}

    lang = payload.get("lang")
    if lang is not None:
        if lang not in SUPPORTED_LANGS:
            return {}, "Unsupported language"
        clean["lang"] = lang

    theme = payload.get("theme")
    if theme is not None:
        if theme not in THEMES:
            return {}, "Unsupported theme"
        clean["theme"] = theme

    accent = payload.get("accent")
    if accent is not None:
        if not isinstance(accent, str) or not _ACCENT_RE.match(accent):
            return {}, "Invalid accent"
        clean["accent"] = accent

    recent = payload.get("recent")
    if recent is not None:
        if not isinstance(recent, list):
            return {}, "recent must be a list"
        cleaned_recent: list[str] = []
        for item in recent:
            if not isinstance(item, str):
                return {}, "recent must contain strings"
            item = item.strip()
            if not item or len(item) > 32:
                continue
            if item not in cleaned_recent:
                cleaned_recent.append(item)
            if len(cleaned_recent) >= MAX_RECENT:
                break
        clean["recent"] = cleaned_recent

    return clean, None


# ---------------------------------------------------------------------------
# Search index
# ---------------------------------------------------------------------------
def get_search():
    global _search
    if _search is None:
        with _search_lock:
            if _search is None:
                _search = get_search_index(EMOJI_DATA)
    return _search


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/emojis")
def api_emojis():
    response = jsonify(EMOJI_DATA)
    # The catalog only changes when the app restarts.
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.route("/api/search")
def api_search():
    raw_query = request.args.get("q", "")
    lang = request.args.get("lang", "en")
    if lang not in SUPPORTED_LANGS:
        lang = "en"
    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
    except (TypeError, ValueError):
        limit = DEFAULT_LIMIT
    limit = max(1, min(limit, MAX_LIMIT))

    if len(raw_query) > MAX_QUERY_LENGTH:
        return jsonify({"error": "Query too long"}), 400

    payload = get_search().search(raw_query, lang=lang, limit=limit)
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/settings", methods=["GET"])
def get_settings():
    ip = get_client_ip()
    with _settings_lock:
        all_settings = load_all_settings()
    user_settings = all_settings.get(ip)
    if not isinstance(user_settings, dict):
        user_settings = {}
    response = jsonify(user_settings)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/settings", methods=["POST"])
def save_settings():
    ip = get_client_ip()
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"error": "Invalid JSON"}), 400

    clean, error = validate_settings(payload)
    if error:
        return jsonify({"error": error}), 400

    with _settings_lock:
        all_settings = load_all_settings()
        all_settings[ip] = clean
        # Keep the file bounded when the app is open to the internet.
        if len(all_settings) > MAX_CLIENTS:
            for old_key in list(all_settings)[: len(all_settings) - MAX_CLIENTS]:
                all_settings.pop(old_key, None)
        try:
            save_all_settings(all_settings)
        except OSError:
            app.logger.exception("Could not persist settings")
            return jsonify({"error": "Could not save settings"}), 500

    response = jsonify({"status": "ok", "settings": clean})
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/health")
def api_health():
    stats = get_search().stats()
    return jsonify({"status": "ok", "emoji_count": stats["emojis"],
                    "keyword_count": stats["keywords"]})


@app.errorhandler(HTTPException)
def handle_http_error(error: HTTPException):
    if request.path.startswith("/api/"):
        return jsonify({"error": error.description}), error.code
    return error


@app.errorhandler(413)
def handle_too_large(error):  # pragma: no cover - defensive
    return jsonify({"error": "Payload too large"}), 413


@app.errorhandler(500)
def handle_server_error(error):  # pragma: no cover - defensive
    if request.path.startswith("/api/"):
        return jsonify({"error": "Internal server error"}), 500
    return error


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


ensure_data_dir()
_empty_settings_file()

if __name__ == "__main__":
    host = os.environ.get("BOTYARA_HOST", "0.0.0.0")
    port = int(os.environ.get("BOTYARA_PORT", os.environ.get("PORT", "5000")))
    debug = os.environ.get("BOTYARA_DEBUG", "").lower() in {"1", "true", "yes", "on"}
    # Warm the search index so the first keystroke is instant.
    get_search()
    app.run(host=host, port=port, debug=debug, threaded=True)
