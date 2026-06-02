"""
Device Registry Service — порт 8112
"""

from __future__ import annotations

import sys
from pathlib import Path

from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PORT = 8112
_DEVICES: dict[str, dict] = {}


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "service": "device-registry"})

    @app.post("/devices/register")
    def register():
        data = request.get_json(silent=True) or {}
        sid = data.get("sensor_id")
        if not sid:
            return jsonify({"error": "требуется sensor_id"}), 400
        _DEVICES[sid] = {
            "sensor_id": sid,
            "room_id": data.get("room_id", "room-101"),
            "metric_types": data.get("metric_types", ["temperature"]),
            "enabled": True,
        }
        return jsonify(_DEVICES[sid]), 201

    @app.get("/devices/<sensor_id>")
    def get_device(sensor_id: str):
        d = _DEVICES.get(sensor_id)
        if not d:
            return jsonify({"error": "не найдено"}), 404
        return jsonify(d)

    @app.get("/devices/room/<room_id>")
    def by_room(room_id: str):
        items = [d for d in _DEVICES.values() if d["room_id"] == room_id]
        return jsonify(items)

    @app.put("/devices/<sensor_id>/disable")
    def disable(sensor_id: str):
        d = _DEVICES.get(sensor_id)
        if not d:
            return jsonify({"error": "не найдено"}), 404
        d["enabled"] = False
        return jsonify({"ok": True})

    return app


def is_sensor_enabled(sensor_id: str) -> bool:
    d = _DEVICES.get(sensor_id)
    return bool(d and d.get("enabled", True))


if __name__ == "__main__":
    print(f"Device Registry http://127.0.0.1:{PORT}")
    create_app().run(host="127.0.0.1", port=PORT, debug=False)
