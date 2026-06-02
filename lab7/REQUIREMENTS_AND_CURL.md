# Lab7 Requirements + Curl (Redis)

## Требования
- Rate limiter (Redis INCR/EXPIRE) для login/register/search.
- SSE + Redis Pub/Sub (personal/global notifications).
- Redis Hash sessions + touch TTL + sessions list.
- Leaderboard (ZSET), increment, weekly board TTL.
- Achievements queue (List + worker + DLQ).
- Streams `events:game` для аудита.

## Запуск
```bash
redis-server
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab7
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Curl checks
```bash
# sessions
curl -i -s -c /tmp/l7.cookie -X POST localhost:8097/api/login -H 'Content-Type: application/json' -d '{"userId":"u1","email":"u1@x","role":"user"}'
curl -s -b /tmp/l7.cookie localhost:8097/api/auth/me
curl -s -b /tmp/l7.cookie localhost:8097/api/auth/sessions

# rate limit login (6th should be 429)
for i in {1..6}; do curl -i -s -X POST localhost:8097/api/login -H 'Content-Type: application/json' -d '{"userId":"u2"}' | head -n 1; done

# leaderboard
curl -s -X POST localhost:8097/api/scores -H 'Content-Type: application/json' -d '{"userId":"u1","username":"alice","score":100}'
curl -s -X POST localhost:8097/api/scores/increment -H 'Content-Type: application/json' -d '{"userId":"u1","delta":-150}'
curl -s localhost:8097/api/leaderboard

# queue
curl -s -X POST localhost:8097/api/achievements/enqueue -H 'Content-Type: application/json' -d '{"userId":"u1","achievement":"first_win"}'
sleep 2
curl -s localhost:8097/api/achievements/stats

# stream events
curl -s localhost:8097/api/events
```
