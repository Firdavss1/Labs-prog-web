"""
Telemetry Service — приём данных сенсоров. Порт 8111
"""

from __future__ import annotations

import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.event_bus import produce
from common.tracing_util import log_event, new_request_id

PORT = 8111
REGISTRY_URL = "http://127.0.0.1:8112"
ALLOWED_METRICS = {"temperature", "humidity", "co2", "motion", "light"}

_room_history: dict[str, list[dict]] = defaultdict(list)


def _normalize_event(data: dict) -> dict | None:
    required = {"sensor_id", "room_id", "metric", "value"}
    if not required.issubset(data.keys()):
        return None
    if data["metric"] not in ALLOWED_METRICS:
        return None
    return {
        "sensor_id": str(data["sensor_id"]),
        "room_id": str(data["room_id"]),
        "metric": str(data["metric"]),
        "value": float(data["value"]),
        "timestamp": data.get("timestamp") or datetime.now(timezone.utc).isoformat(),
    }


def _check_registry(sensor_id: str) -> bool:
    try:
        r = requests.get(f"{REGISTRY_URL}/devices/{sensor_id}", timeout=2)
        if r.status_code != 200:
            return True
        return r.json().get("enabled", True)
    except Exception:
        return True


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "telemetry"})

    @app.post("/telemetry")
    def ingest():
        rid = request.headers.get("X-Request-ID", new_request_id())
        data = request.get_json(silent=True) or {}
        event = _normalize_event(data)
        if not event:
            return jsonify({"error": "недопустимая телеметрия"}), 400
        if not _check_registry(event["sensor_id"]):
            return jsonify({"error": "сенсор отключён"}), 403
        _room_history[event["room_id"]].append(event)
        produce("sensor-stream", event, key=event["room_id"], headers={"X-Request-ID": rid})
        log_event("telemetry", "ingested", request_id=rid, **event)
        return jsonify({"ok": True, "event": event}), 201

    @app.post("/telemetry/batch")
    def ingest_batch():
        items = request.get_json(silent=True) or []
        ok = 0
        for item in items:
            event = _normalize_event(item)
            if event and _check_registry(event["sensor_id"]):
                produce("sensor-stream", event, key=event["room_id"])
                ok += 1
        return jsonify({"accepted": ok})

    @app.get("/telemetry/room/<room_id>")
    def room_history(room_id: str):
        return jsonify(_room_history.get(room_id, [])[-50:])

    @app.post("/telemetry/external")
    def external_hint():
        return jsonify(
            {
                "hint": "Запустите collector.py для импорта из ThingSpeak",
                "example": "python collector.py --source thingspeak --channel 2427201",
            }
        )

    return app


if __name__ == "__main__":
    print(f"Telemetry Service http://127.0.0.1:{PORT}")
    create_app().run(host="127.0.0.1", port=PORT, debug=False)
