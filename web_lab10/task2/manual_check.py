"""
Задание 2 — IoT Smart Campus.

Запуск (память, без Kafka):
  python device_registry.py      :8112
  python telemetry_service.py    :8111
  python alert_engine.py         :8113
  set PORT=8114 && set INSTANCE_ID=alert-2 && python alert_engine.py
  python gateway.py              :8110
  python collector.py --source synthetic

Чеклист: python manual_check.py
"""

B = "http://127.0.0.1:8110"
API_KEY = "sensor-key-001"

TEXT = """
================================================================================
ЗАДАНИЕ 2 — Smart Campus IoT
Gateway: {b}   Header: X-API-Key: {key}
================================================================================

1. Регистрация сенсора
   POST {b}/devices/register
   Body: {{"sensor_id":"S-101","room_id":"room-101","metric_types":["temperature","co2"]}}

2. Телеметрия (температура норм)
   POST {b}/telemetry
   Body: {{"sensor_id":"S-101","room_id":"room-101","metric":"temperature","value":22.5}}

3. Перегрев (>28) → alert
   POST {b}/telemetry  value: 29.5  metric: temperature
   GET  http://127.0.0.1:8113/alerts  → alert.overheat

4. CO2 > 1000
   POST {b}/telemetry  metric: co2  value: 1200

5. Отключить сенсор
   PUT http://127.0.0.1:8112/devices/S-101/disable
   POST {b}/telemetry  → 403

6. System health
   GET {b}/system/health

7. Dashboard
   GET {b}/dashboard/campus  (HTML в браузере)

8. Collector (внешний источник)
   python collector.py --source synthetic
   или thingspeak --channel 2427201

Тесты: pytest task2/tests/test_scenarios.py -v
"""


def main() -> None:
    print(TEXT.format(b=B, key=API_KEY))


if __name__ == "__main__":
    main()
