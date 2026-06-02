"""
Запуск всех сервисов lab10 одной командой + тесты.

  python run.py --task1          # только задание 1
  python run.py --task2          # только задание 2
  python run.py --all            # оба задания
  python run.py --task1 --test   # запуск + проверки
  python run.py --all --test

Ctrl+C — остановить все процессы.
"""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

PROCESSES: list[subprocess.Popen] = []


def _env(extra: dict | None = None) -> dict:
    e = os.environ.copy()
    # file — локальная шина между subprocess без внешнего Redis
    e.setdefault("EVENT_BUS", "file")
    e.setdefault("EVENT_BUS_FILE", str(ROOT / ".lab10_event_bus.sqlite3"))
    e.setdefault("REDIS_URL", "redis://localhost:6379/2")
    if extra:
        e.update(extra)
    return e


def start(script: str, extra_env: dict | None = None, name: str = "") -> None:
    path = ROOT / script
    p = subprocess.Popen(
        [sys.executable, str(path)],
        cwd=str(ROOT),
        env=_env(extra_env),
    )
    PROCESSES.append(p)
    print(f"  [+] {name or script} (pid {p.pid})")


def stop_all() -> None:
    for p in PROCESSES:
        if p.poll() is None:
            p.terminate()
    for p in PROCESSES:
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()


def wait_ready(seconds: float = 4) -> None:
    print(f"Ожидание запуска ({seconds} с)...")
    time.sleep(seconds)
    dead = [p for p in PROCESSES if p.poll() is not None]
    if dead:
        print("Внимание: часть процессов упала. Закройте старые python run.py / task*.py и повторите.")
        if sys.platform == "win32":
            print("  Порт 50051 занят?  netstat -ano | findstr 50051")


def run_pytest_task2() -> int:
    print("\n--- pytest task2 ---")
    return subprocess.call(
        [sys.executable, "-m", "pytest", "task2/tests/test_scenarios.py", "-v", "--tb=short"],
        cwd=str(ROOT),
    )


def test_task1() -> bool:
    print("\n--- проверка task1 ---")
    try:
        import requests
    except ImportError:
        print("Установите requests: pip install requests")
        return False

    base = "http://127.0.0.1:8100"
    ok = True

    def check(name: str, cond: bool, detail: str = ""):
        nonlocal ok
        mark = "OK" if cond else "FAIL"
        print(f"  [{mark}] {name} {detail}")
        ok = ok and cond

    try:
        r = requests.post(f"{base}/api/auth/token", json={"student_id": "student1"}, timeout=5)
        check("token", r.status_code == 200, str(r.status_code))
        token = r.json().get("token", "")
        h = {"Authorization": f"Bearer {token}"}

        r = requests.get(f"{base}/api/courses", headers=h, timeout=5)
        check("courses", r.status_code == 200)

        r = requests.post(
            f"{base}/api/progress/watch",
            headers=h,
            json={"course_id": "c1", "lesson_id": "c1-l1", "watch_seconds": 90},
            timeout=5,
        )
        check("progress watch", r.status_code == 200, str(r.json()))

        time.sleep(1)
        r = requests.get(f"{base}/api/recommendations", headers=h, timeout=5)
        check("recommendations", r.status_code == 200)

        r = requests.get(f"{base}/dashboard/student/student1", headers=h, timeout=5)
        check("dashboard", r.status_code == 200 and "completion_percent" in r.json())
    except Exception as exc:
        print(f"  [FAIL] ошибка: {exc}")
        ok = False
    return ok


def test_task2() -> bool:
    print("\n--- проверка task2 ---")
    try:
        import requests
    except ImportError:
        return False

    base = "http://127.0.0.1:8110"
    key = {"X-API-Key": "sensor-key-001"}
    ok = True

    def check(name: str, cond: bool, detail: str = ""):
        nonlocal ok
        print(f"  [{'OK' if cond else 'FAIL'}] {name} {detail}")
        ok = ok and cond

    try:
        r = requests.post(
            f"{base}/devices/register",
            headers=key,
            json={"sensor_id": "S-101", "room_id": "room-101", "metric_types": ["temperature"]},
            timeout=5,
        )
        check("register", r.status_code in (200, 201))

        r = requests.post(
            f"{base}/telemetry",
            headers=key,
            json={"sensor_id": "S-101", "room_id": "room-101", "metric": "temperature", "value": 22},
            timeout=5,
        )
        check("telemetry ok", r.status_code == 201)

        r = requests.post(
            f"{base}/telemetry",
            headers=key,
            json={"sensor_id": "S-101", "room_id": "room-101", "metric": "temperature", "value": 30},
            timeout=5,
        )
        check("overheat send", r.status_code == 201)

        types = []
        for _ in range(10):
            time.sleep(0.5)
            alerts = []
            for alert_port in (8113, 8114):
                r = requests.get(f"http://127.0.0.1:{alert_port}/alerts", timeout=5)
                alerts.extend(r.json())
            types = [a.get("type") for a in alerts]
            if "alert.overheat" in types:
                break
        check("alert.overheat", "alert.overheat" in types, str(types))

        r = requests.get(f"{base}/system/health", timeout=5)
        check("system health", r.status_code == 200)
    except Exception as exc:
        print(f"  [FAIL] {exc}")
        ok = False
    return ok


def launch_task1() -> None:
    print("\n== Задание 1 ==")
    start("task1/progress_service.py", name="Progress gRPC :50051")
    time.sleep(2)  # gRPC должен подняться первым
    start("task1/course_service.py", name="Course :8101")
    start("task1/recommendation_service.py", {"PORT": "8103", "INSTANCE_ID": "rec-1"}, "Recommendation :8103")
    start("task1/recommendation_service.py", {"PORT": "8104", "INSTANCE_ID": "rec-2"}, "Recommendation :8104")
    start("task1/gateway.py", name="Gateway :8100")


def launch_task2() -> None:
    print("\n== Задание 2 ==")
    start("task2/device_registry.py", name="Registry :8112")
    start("task2/telemetry_service.py", name="Telemetry :8111")
    start("task2/alert_engine.py", {"PORT": "8113", "INSTANCE_ID": "alert-1"}, "Alert :8113")
    start("task2/alert_engine.py", {"PORT": "8114", "INSTANCE_ID": "alert-2"}, "Alert :8114")
    start("task2/gateway.py", name="IoT Gateway :8110")
    # collector в фоне — несколько synthetic событий
    start(
        "task2/collector.py",
        {},
        "Collector (synthetic)",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Запуск web_lab10")
    parser.add_argument("--task1", action="store_true", help="Задание 1")
    parser.add_argument("--task2", action="store_true", help="Задание 2")
    parser.add_argument("--all", action="store_true", help="Оба задания")
    parser.add_argument("--test", action="store_true", help="Запустить проверки")
    parser.add_argument(
        "--keep-alive",
        action="store_true",
        help="После тестов не выключать сервисы (по умолчанию выключаются)",
    )
    args = parser.parse_args()

    if not (args.task1 or args.task2 or args.all):
        args.all = True

    print("web_lab10 — единый запуск (EVENT_BUS=file, Redis не нужен)")
    print("Убедитесь: pip install -r requirements.txt\n")

    try:
        from common.event_bus import clear_bus

        clear_bus()
    except Exception as exc:
        print(f"Redis недоступен ({exc}). Запустите Redis или: set EVENT_BUS=memory для одного процесса.")
        if (args.all or args.task2) and args.test:
            sys.exit(1)

    if args.all or args.task1:
        launch_task1()
    if args.all or args.task2:
        launch_task2()

    wait_ready(5 if args.all else 4)

    exit_code = 0
    if args.test:
        t1 = test_task1() if (args.all or args.task1) else True
        t2_pytest = run_pytest_task2() if (args.all or args.task2) else 0
        t2_http = test_task2() if (args.all or args.task2) else True
        print("\n=== Итог ===")
        if args.all or args.task1:
            print(f"  task1 HTTP: {'PASS' if t1 else 'FAIL'}")
            exit_code |= 0 if t1 else 1
        if args.all or args.task2:
            print(f"  task2 pytest: {'PASS' if t2_pytest == 0 else 'FAIL'}")
            print(f"  task2 HTTP:   {'PASS' if t2_http else 'FAIL'}")
            exit_code |= t2_pytest | (0 if t2_http else 1)
        if not args.keep_alive:
            stop_all()
            sys.exit(exit_code)
    else:
        print("\nСервисы работают. Postman:")
        print("  task1: http://127.0.0.1:8100")
        print("  task2: http://127.0.0.1:8110  (X-API-Key: sensor-key-001)")
        print("\nПроверки: python run.py --all --test")
        print("Ctrl+C для остановки")

    try:
        while True:
            time.sleep(1)
            dead = [p for p in PROCESSES if p.poll() is not None]
            if dead and len(dead) == len(PROCESSES):
                print("Все процессы завершились.")
                break
    except KeyboardInterrupt:
        print("\nОстановка...")
    finally:
        stop_all()


if __name__ == "__main__":
    if sys.platform == "win32":
        signal.signal(signal.SIGBREAK, lambda *_: stop_all())
    main()
