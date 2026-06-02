# Lab4 Requirements + Curl (JWT + RBAC)

## Требования
- Регистрация, логин, refresh, logout.
- Access JWT HS256 (15m), Refresh JWT HS256 (7d), rotation.
- Refresh в cookie `HttpOnly` path `/auth/refresh`.
- Хранение refresh как SHA-256 hash.
- Роли user/manager/admin с наследованием.
- Task CRUD с разграничением прав.
- `/api/users` manager+, смена роли/деактивация только admin.
- При смене роли/деактивации — инвалидировать refresh токены.
- `401` vs `403` различаются.

## Запуск
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab4
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Curl-проверки
```bash
# register user
curl -s -X POST localhost:8094/auth/register -H 'Content-Type: application/json' -d '{"email":"u1@local","password":"u1pass"}'

# login user, save cookies
curl -i -s -c /tmp/lab4.cookie -X POST localhost:8094/auth/login -H 'Content-Type: application/json' -d '{"email":"u1@local","password":"u1pass"}'

# refresh via cookie
curl -s -b /tmp/lab4.cookie -X POST localhost:8094/auth/refresh

# login admin
curl -s -X POST localhost:8094/auth/login -H 'Content-Type: application/json' -d '{"email":"admin@local","password":"admin123"}'

# create task (need access token from login response)
curl -s -X POST localhost:8094/api/tasks -H "Authorization: Bearer <ACCESS>" -H 'Content-Type: application/json' -d '{"title":"t1","description":"d1"}'

# status change by user -> 403
curl -i -s -X PATCH localhost:8094/api/tasks/<TASK_ID>/status -H "Authorization: Bearer <USER_ACCESS>" -H 'Content-Type: application/json' -d '{"status":"done"}'

# status change by manager -> 200
curl -s -X POST localhost:8094/auth/login -H 'Content-Type: application/json' -d '{"email":"manager@local","password":"manager123"}'
curl -i -s -X PATCH localhost:8094/api/tasks/<TASK_ID>/status -H "Authorization: Bearer <MANAGER_ACCESS>" -H 'Content-Type: application/json' -d '{"status":"done"}'

# deactivate user by admin
curl -i -s -X PATCH localhost:8094/api/users/<USER_ID>/deactivate -H "Authorization: Bearer <ADMIN_ACCESS>"
```
