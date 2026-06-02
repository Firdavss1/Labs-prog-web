"""
IoT API Gateway — API key, routing. Порт 8110
"""

from __future__ import annotations

import sys
import time
from collections import defaultdict
from pathlib import Path

import requests
from flask import Flask, g, jsonify, request, render_template_string

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.tracing_util import new_request_id, new_traceparent

PORT = 8110
API_KEYS = {"sensor-key-001", "sensor-key-002"}
TELEMETRY = "http://127.0.0.1:8111"
REGISTRY = "http://127.0.0.1:8112"
ALERT_URLS = ["http://127.0.0.1:8113", "http://127.0.0.1:8114"]

_rate: dict[str, list[float]] = defaultdict(list)
_rr = 0


def require_api_key():
    key = request.headers.get("X-API-Key", "")
    return key in API_KEYS


def rate_ok(sensor_id: str, limit: int = 100, window: int = 60) -> bool:
    now = time.time()
    _rate[sensor_id] = [t for t in _rate[sensor_id] if now - t < window]
    if len(_rate[sensor_id]) >= limit:
        return False
    _rate[sensor_id].append(now)
    return True


def pick_alert_url() -> str:
    global _rr
    url = ALERT_URLS[_rr % len(ALERT_URLS)]
    _rr += 1
    return url


DASHBOARD_HTML = """
<!DOCTYPE html><html><head><meta charset="utf-8"><title>Campus</title>
<style>body{font-family:sans-serif;margin:20px} table{border-collapse:collapse}
td,th{border:1px solid #ccc;padding:8px}</style></head><body>
<h1>Smart Campus Dashboard</h1>
<h2>Последние алерты</h2>
<ul>{% for a in alerts %}<li>{{a.type}} — {{a.room_id}} — {{a.detail}}</li>{% endfor %}</ul>
<h2>Комнаты (телеметрия)</h2>
<pre>{{rooms}}</pre>
</body></html>
"""


def create_app() -> Flask:
    app = Flask(__name__)

    @app.before_request
    def trace():
        g.request_id = request.headers.get("X-Request-ID") or new_request_id()
        g.traceparent = request.headers.get("traceparent") or new_traceparent()

    @app.post("/telemetry")
    @app.post("/telemetry/batch")
    def proxy_telemetry():
        if not require_api_key():
            return jsonify({"error": "недействующий ключ API"}), 401
        data = request.get_json(silent=True) or {}
        sensor = data.get("sensor_id") if isinstance(data, dict) else "batch"
        if not rate_ok(str(sensor)):
            return jsonify({"error": "превышен лимит запросов"}), 429
        path = "/telemetry/batch" if request.path.endswith("/batch") else "/telemetry"
        r = requests.post(
            f"{TELEMETRY}{path}",
            json=data,
            headers={"X-Request-ID": g.request_id},
            timeout=5,
        )
        return jsonify(r.json()), r.status_code

    @app.get("/telemetry/room/<room_id>")
    def room(room_id: str):
        r = requests.get(f"{TELEMETRY}/telemetry/room/{room_id}", timeout=5)
        return jsonify(r.json()), r.status_code

    @app.post("/devices/register")
    @app.get("/devices/<path:sub>")
    def proxy_registry(sub: str = ""):
        if request.method == "POST":
            r = requests.post(f"{REGISTRY}/devices/register", json=request.get_json(), timeout=5)
        elif sub.startswith("room/"):
            r = requests.get(f"{REGISTRY}/devices/{sub}", timeout=5)
        else:
            r = requests.get(f"{REGISTRY}/devices/{sub}", timeout=5)
        return jsonify(r.json()), r.status_code

    @app.get("/system/health")
    def system_health():
        services = {}
        for name, url in [
            ("telemetry", f"{TELEMETRY}/health"),
            ("registry", f"{REGISTRY}/health"),
            ("alert", f"{pick_alert_url()}/health"),
        ]:
            try:
                services[name] = requests.get(url, timeout=2).json()
            except Exception as exc:
                services[name] = {"status": "down", "error": str(exc)}
        return jsonify(services)

    @app.get("/dashboard/campus")
    def dashboard():
        alerts = requests.get(f"{pick_alert_url()}/alerts", timeout=3).json()
        rooms = requests.get(f"{TELEMETRY}/telemetry/room/room-101", timeout=3).json()
        return render_template_string(DASHBOARD_HTML, alerts=alerts, rooms=rooms)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "iot-gateway"})

    return app


if __name__ == "__main__":
    print(f"IoT Gateway http://127.0.0.1:{PORT}")
    print("Заголовок: X-API-Key: sensor-key-001")
    create_app().run(host="127.0.0.1", port=PORT, debug=False)
