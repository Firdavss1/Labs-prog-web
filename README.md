# Labs

## Запуск

Для lab1..lab7 запустите нужную лабораторию отдельно:

```bash
cd lab1
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab2
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab3
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab4
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab5
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab6
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

```bash
cd lab7
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

Для `web_lab10` (lab10) используйте одну из команд:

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
## Проверка сборки

```bash
for i in 1 2 3 4 5 6 7; do
  (cd lab$i && GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go build ./...)
done
```

## Структура

- `lab1` — HTTP/REST: анализ пользователей JSONPlaceholder + HTTP inspector.
- `lab2` — SQL аналитика и рекомендации (SQLite, SQL запросы, аудит).
- `lab3` — SQL схема онлайн-курсов + аналитические запросы.
- `lab4` — JWT + RBAC для задач (регистрация/логин/CRUD задач).
- `lab5` — роли и управление статьями (token auth, CRUD).
- `lab6` — secure reviews API (валидация, SQL placeholders, basic XSS sanitation).
- `lab7` — Redis: rate limit + leaderboard.
- `web_lab10` — лаба 10: микросервисы на Python (online learning + IoT Campus).

## Важно

Код собран и компилируется во всех 7 лабораториях. Для выполнения runtime-сценариев нужны внешние сервисы:
- `lab1` — интернет к `jsonplaceholder.typicode.com` и `httpbin.org`
- `lab7` — локальный Redis на `localhost:6379`

