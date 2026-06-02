# Lab6 Requirements + Curl

## Task2 (secure reviews API)
- SQL placeholders + numeric productId validation.
- XSS sanitize с whitelist тегов.
- CSRF Double Submit Cookie.
- Session cookie HttpOnly + SameSite strict.
- Rate limit: 3 reviews/min per IP.
- Admin-only review delete.

## Task3 (OWASP fixes)
- SQLi fixed by placeholders.
- XSS fixed for comments.
- Upload validation: ext+mime, max 5MB, random filename.
- SSRF defense: only https + whitelist + block private/local.
- Publish endpoint admin-only.
- debug/config endpoint absent.

## Запуск
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab6
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Curl checks
```bash
# task2 login admin
curl -i -s -c /tmp/l6.cookie -X POST localhost:8096/task2/api/login -H 'Content-Type: application/json' -d '{"username":"admin","password":"admin123"}'

# get products and csrf cookie
curl -i -s -b /tmp/l6.cookie -c /tmp/l6.cookie localhost:8096/task2/api/products

# post review with csrf header
CSRF=$(grep csrf-token /tmp/l6.cookie | awk '{print $7}')
curl -i -s -b /tmp/l6.cookie -X POST localhost:8096/task2/api/products/1/reviews -H "X-CSRF-Token: $CSRF" -H 'Content-Type: application/json' -d '{"body":"<b>ok</b><script>alert(1)</script>"}'

# task3 upload bad file -> 400
curl -i -s -b /tmp/l6.cookie -F "file=@/etc/hosts" localhost:8096/task3/upload

# task3 ssrf localhost blocked -> 400
curl -i -s -b /tmp/l6.cookie "localhost:8096/task3/preview?url=http://127.0.0.1:8096/task3/debug/config"
```
