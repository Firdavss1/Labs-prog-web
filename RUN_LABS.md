# Запуск и управление lab1–lab7

## Подготовка

В корне `/Users/firdavsnasrulloev/Downloads/labs` выполните:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -U pip setuptools wheel
```

## Запуск скрипта управления

Скрипт `labctl.sh` позволяет запускать и останавливать лабы:

```bash
# показать справку
./labctl.sh help

# запустить lab2
./labctl.sh start 2

# остановить lab2
./labctl.sh stop 2

# проверить статус lab2
./labctl.sh status 2

# открыть лог lab2
./labctl.sh logs 2

# запустить lab3 в foreground
./labctl.sh run 3
```

## Удобные команды

```bash
# запустить все лабы в фоне
./labctl.sh start-all

# остановить все лабы
./labctl.sh stop-all

# запустить все лабы и посмотреть все логи сразу
./labctl.sh run-all

# показать все логи сразу без перезапуска
./labctl.sh logs-all
```

## Логи и PID

- Логи пишутся в каталог `logs/`
- PID-файлы создаются в каталоге `.pids/`

## Сеть

Каждая лаба использует свой порт:

- `lab1` — одноразовая утилита (не слушает порт)
- `lab2` — порт `8092`
- `lab3` — порт `8093`
- `lab4` — порт `8094`
- `lab5` — порт `8095`
- `lab6` — порт `8096`
- `lab7` — порт `8097`
- `web_lab10` — lab10: порты `8100` и `8110`

## Ссылки для открытия

- `lab2`:
  - `http://localhost:8092/recommend/history`
  - `http://localhost:8092/recommend/similar`
  - `http://localhost:8092/recommend/collab`
  - `http://localhost:8092/playlist/generate`
  - `http://localhost:8092/dashboard`
  - `http://localhost:8092/perf`

- `lab3`:
  - `http://localhost:8093/stats/course`
  - `http://localhost:8093/stats/top-teachers`
  - `http://localhost:8093/stats/raw-vs-query`

- `lab4`:
  - `POST http://localhost:8094/auth/register`
  - `POST http://localhost:8094/auth/login`
  - `POST http://localhost:8094/auth/refresh`
  - `POST http://localhost:8094/auth/logout`
  - `GET http://localhost:8094/auth/me`
  - `GET http://localhost:8094/api/tasks`

- `lab5`:
  - `GET http://localhost:8095/api/articles`
  - `POST http://localhost:8095/auth/token`
  - `POST http://localhost:8095/api/articles`
  - `PATCH http://localhost:8095/api/articles/<articleId>/publish`
  - `GET http://localhost:8095/api/articles/<articleId>/comments`

- `lab6`:
  - `POST http://localhost:8096/task2/api/login`
  - `GET http://localhost:8096/task2/api/products`
  - `GET http://localhost:8096/task2/api/products/1/reviews`
  - `POST http://localhost:8096/task3/login`
  - `GET http://localhost:8096/task3/articles/1`

- `lab7`:
  - `POST http://localhost:8097/api/login`
  - `POST http://localhost:8097/api/register`
  - `GET http://localhost:8097/api/auth/me`
  - `GET http://localhost:8097/api/leaderboard`
  - `POST http://localhost:8097/api/scores`

- `web_lab10`:
  - `POST http://localhost:8100/api/auth/token`
  - `GET http://localhost:8100/api/courses`
  - `POST http://localhost:8100/api/progress/watch`
  - `GET http://localhost:8110/system/health`
  - `GET http://localhost:8110/dashboard/campus`

## Примечание

Для `lab7` требуется доступ к Redis. По умолчанию используется `redis://localhost:6379/0`. Если Redis находится в другом месте, задайте:

```bash
export REDIS_URL=redis://user:pass@host:6379/0
```
