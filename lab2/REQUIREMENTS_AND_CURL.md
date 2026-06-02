# Lab2 Requirements + Curl

## Требования
- Рекомендации по истории покупок.
- Поиск похожих клиентов.
- Collaborative filtering рекомендации.
- Генерация персонального плейлиста (сохранение в таблицу).
- Dashboard статистики рекомендаций.
- Аудит операций + мониторинг производительности запросов.

## Запуск
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab2
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Проверки
```bash
curl -s http://localhost:8092/recommend/history
curl -s http://localhost:8092/recommend/similar
curl -s http://localhost:8092/recommend/collab
curl -s -X POST http://localhost:8092/playlist/generate
curl -s http://localhost:8092/dashboard
curl -s http://localhost:8092/perf
```
