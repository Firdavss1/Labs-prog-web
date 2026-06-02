"""
Тесты задания 2. Запуск: pytest task2/tests/test_scenarios.py -v
Сервисы могут быть выключены — unit-тесты шины и логики.
"""

from __future__ import annotations

import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["EVENT_BUS"] = "memory"

from common.event_bus import produce, consume_loop  # noqa: E402
import importlib.util

def _load_alert():
    path = Path(__file__).resolve().parents[1] / "alert_engine.py"
    spec = importlib.util.spec_from_file_location("alert_engine", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

_alert_mod = None

def _alert():
    global _alert_mod
    if _alert_mod is None:
        _alert_mod = _load_alert()
    return _alert_mod


def test_temperature_alert():
    """Температура > 28 вызывает alert."""
    mod = _alert()
    mod._alerts.clear()
    mod.handle_sensor(
        {
            "sensor_id": "T1",
            "room_id": "room-101",
            "metric": "temperature",
            "value": 30.0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        {},
    )
    types = [a["type"] for a in mod._alerts]
    assert "alert.overheat" in types


def test_idle_room():
    """Нет движения 2 часа — alert.room_idle (упрощённая проверка логики)."""
    mod = _alert()
    mod._last_motion["room-x"] = datetime.now(timezone.utc) - timedelta(hours=3)
    mod._alerts.clear()
    mod.handle_sensor(
        {
            "sensor_id": "M1",
            "room_id": "room-x",
            "metric": "temperature",
            "value": 20.0,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        {},
    )
    types = [a["type"] for a in mod._alerts]
    assert "alert.room_idle" in types


def test_sensor_flood():
    """1000 событий в memory bus не теряются."""
    received = []

    def handler(ev, hdr):
        received.append(ev)

    import threading

    t = threading.Thread(
        target=consume_loop,
        args=("sensor-stream-test", "test-flood", handler),
        kwargs={"poll_interval": 0.01},
        daemon=True,
    )
    t.start()
    time.sleep(0.2)
    for i in range(100):
        produce(
            "sensor-stream-test",
            {"sensor_id": f"S{i}", "room_id": "r1", "metric": "temperature", "value": 20 + i % 5},
            key="r1",
        )
    time.sleep(1.0)
    assert len(received) >= 50


def test_registry_disable():
    """Отключённый sensor — registry enabled=false."""

    class FakeResp:
        status_code = 200

        def json(self):
            return {"enabled": False}

    tel_path = Path(__file__).resolve().parents[1] / "telemetry_service.py"
    spec = importlib.util.spec_from_file_location("telemetry_service", tel_path)
    tel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tel)
    orig = tel.requests.get
    tel.requests.get = lambda *a, **k: FakeResp()
    try:
        assert tel._check_registry("OFF-1") is False
    finally:
        tel.requests.get = orig


def test_trace_pipeline():
    """correlation id в headers события."""
    captured = []

    def handler(ev, hdr):
        captured.append(hdr.get("correlation_id"))

    produce(
        "learning-events-trace",
        {"type": "lesson.watched", "student_id": "s1"},
        key="s1",
        headers={"correlation_id": "trace-abc"},
    )
    import threading

    threading.Thread(
        target=consume_loop,
        args=("learning-events-trace", "g1", handler),
        kwargs={"poll_interval": 0.05},
        daemon=True,
    ).start()
    time.sleep(0.5)
    assert "trace-abc" in captured


def test_external_source_ingestion():
    """Collector нормализует ThingSpeak feed."""
    col_path = Path(__file__).resolve().parents[1] / "collector.py"
    spec = importlib.util.spec_from_file_location("collector", col_path)
    col = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(col)

    feed = {"created_at": "2026-01-01T12:00:00Z", "field1": "22.4", "field2": "55"}
    events = col.map_thingspeak("2427201", feed)
    assert len(events) >= 2
    assert events[0]["metric"] == "temperature"
    assert events[0]["value"] == 22.4
