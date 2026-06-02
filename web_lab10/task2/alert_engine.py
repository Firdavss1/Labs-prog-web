"""
Alert Engine — Kafka consumer. HTTP health :8113
"""

from __future__ import annotations

import sys
import threading
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.event_bus import consume_loop, produce
from common.tracing_util import log_event

PORT = int(__import__("os").environ.get("PORT", "8113"))
INSTANCE = __import__("os").environ.get("INSTANCE_ID", "alert-1")

_alerts: deque = deque(maxlen=200)
_last_temp: dict[str, float] = {}
_last_motion: dict[str, datetime] = {}
_healthy = True


def _emit(alert_type: str, room_id: str, detail: dict) -> None:
    alert = {
        "type": alert_type,
        "room_id": room_id,
        "detail": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "instance": INSTANCE,
    }
    _alerts.append(alert)
    produce("campus-alerts", alert, key=room_id)
    log_event("alert-engine", alert_type, room_id=room_id, instance=INSTANCE)


def handle_sensor(event: dict, headers: dict) -> None:
    global _healthy
    room = event.get("room_id", "")
    metric = event.get("metric", "")
    value = float(event.get("value", 0))
    sensor = event.get("sensor_id", "")

    if metric == "temperature":
        prev = _last_temp.get(room)
        _last_temp[room] = value
        if value > 28:
            _emit("alert.overheat", room, {"temperature": value, "sensor_id": sensor})
        if prev is not None and abs(value - prev) > 5:
            _emit("alert.temperature_spike", room, {"from": prev, "to": value})
    elif metric == "co2" and value > 1000:
        _emit("alert.air_quality", room, {"co2": value, "sensor_id": sensor})
    elif metric == "motion" and value > 0:
        _last_motion[room] = datetime.now(timezone.utc)

    # idle check simplified: if no motion tracked, skip
    for r, last in list(_last_motion.items()):
        idle_h = (datetime.now(timezone.utc) - last).total_seconds() / 3600
        if idle_h > 2:
            _emit("alert.room_idle", r, {"idle_hours": round(idle_h, 1)})


def start_consumer() -> None:
    consume_loop("sensor-stream", f"alert-{INSTANCE}", handle_sensor)


def create_app() -> Flask:
    app = Flask(__name__)

    @app.get("/health")
    def health():
        status = "ok" if _healthy else "unhealthy"
        return jsonify({"status": status, "service": "alert-engine", "instance": INSTANCE})

    @app.get("/alerts")
    def list_alerts():
        return jsonify(list(_alerts)[-20:])

    return app


if __name__ == "__main__":
    threading.Thread(target=start_consumer, daemon=True).start()
    print(f"Alert Engine http://127.0.0.1:{PORT} ({INSTANCE})")
    create_app().run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False)
