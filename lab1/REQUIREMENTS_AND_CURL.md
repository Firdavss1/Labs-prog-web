# Lab1 Requirements + Checks

## Требования
- Получить всех пользователей.
- Для каждого получить todos.
- Посчитать total/completed/%/звезды.
- Вывести отчет.
- Найти most/least productive.
- Создать мотивационную задачу least productive.
- HTTP inspector: headers/query/POST formats/status codes/timeout/basic auth.

## Проверка
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab1
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

Ожидаемо в выводе:
- таблица пользователей
- строка `Most productive` и `Least productive`
- `Motivation task created`
- блок `HTTP INSPECTOR` с прохождением всех тестов
