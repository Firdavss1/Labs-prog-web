# Lab5 Requirements + Curl (Articles Security Platform)

## Требования
- Два роутера: `authRouter` и `apiRouter`.
- Роли reader/author/editor/admin с иерархией.
- JWT auth + RBAC для статей и комментариев.
- `author` создает статьи, `editor` публикует (не свои), `admin` удаляет любые.
- Комментарии: create/read/delete own, editor/admin delete any.
- Санитизация HTML в статьях/комментариях.

## Запуск
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab5
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Curl-проверки
```bash
# issue tokens
curl -s -X POST localhost:8095/auth/token -H 'Content-Type: application/json' -d '{"email":"a@x","role":"author"}'
curl -s -X POST localhost:8095/auth/token -H 'Content-Type: application/json' -d '{"email":"e@x","role":"editor"}'
curl -s -X POST localhost:8095/auth/token -H 'Content-Type: application/json' -d '{"email":"r@x","role":"reader"}'

# author create draft article
curl -s -X POST localhost:8095/api/articles -H "Authorization: Bearer <AUTHOR_TOKEN>" -H 'Content-Type: application/json' -d '{"title":"t","body":"<b>ok</b><script>alert(1)</script>"}'

# reader cannot create article -> 403
curl -i -s -X POST localhost:8095/api/articles -H "Authorization: Bearer <READER_TOKEN>" -H 'Content-Type: application/json' -d '{"title":"x","body":"x"}'

# editor publishes article (not own)
curl -i -s -X PATCH localhost:8095/api/articles/<ARTICLE_ID>/publish -H "Authorization: Bearer <EDITOR_TOKEN>"

# list published
curl -s localhost:8095/api/articles

# reader comment published
curl -s -X POST localhost:8095/api/articles/<ARTICLE_ID>/comments -H "Authorization: Bearer <READER_TOKEN>" -H 'Content-Type: application/json' -d '{"body":"nice <script>bad</script>"}'

# list comments
curl -s localhost:8095/api/articles/<ARTICLE_ID>/comments
```
