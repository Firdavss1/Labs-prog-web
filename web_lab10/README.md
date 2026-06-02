# web_lab10 — Микросервисы

## Быстрый старт

```bash
cd web_lab10
python3 -m pip install -r requirements.txt
```

Запуск по частям:

```bash
cd web_lab10
python3 run.py --task1 --test
```

```bash
cd web_lab10
python3 run.py --task2 --test
```

```bash
cd web_lab10
python3 run.py --all --test
```

Для запуска первой части без автоматического завершения:

```bash
cd web_lab10
python3 run.py --task1 --keep-alive
```

Для запуска второй части без автоматического завершения:

```bash
cd web_lab10
python3 run.py --task2 --keep-alive
```

`--test` запускает встроенные проверки и завершает сервисы после прогрева.

После `--test` процессы гасятся сами. `Ctrl+C` — если запускали с `--keep-alive` или без `--test`.

Без тестов (только поднять сервисы):

```bash
python3 run.py --task1
python3 run.py --task2
```

---

## Что поднимает `run.py`

**Задание 1:** course, progress (gRPC), 2× recommendation, gateway → **http://127.0.0.1:8100**

**Задание 2:** registry, telemetry, 2× alert, gateway, collector → **http://127.0.0.1:8110**

По умолчанию `run.py` использует файловую шину `EVENT_BUS=file`, поэтому Redis не требуется.
Если нужно тестировать подключение к Redis, задайте `REDIS_URL=redis://localhost:6379/2`.
Для реального Kafka используйте `export EVENT_BUS=kafka`.

---

## Postman вручную

**Task 1:** `POST /api/auth/token` → `{"student_id":"student1"}` → Bearer token

**Task 2:** заголовок `X-API-Key: sensor-key-001`

Чеклисты: `python3 task1/manual_check.py` | `python3 task2/manual_check.py`

---

## Ручной запуск (если нужен)

См. таблицы в `task1/manual_check.py` и `task2/manual_check.py` — по одному файлу на терминал.

Для реального Kafka используйте `export EVENT_BUS=kafka`
