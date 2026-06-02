# Lab3 Requirements + Curl

## Требования
- Модели платформы онлайн-курсов: teachers/courses/lessons/students/enrollments/submissions.
- Enrollment с `progress_pct` и `certificate_url`.
- Аналитика: `get_course_stats` и `top_teachers`.
- Демонстрация аналитического запроса (raw/query endpoint).

## Запуск
```bash
cd /Users/mmdokhoyan/PycharmProjects/PythonProject/labs/lab3
GOCACHE=/tmp/go-build-cache GOMODCACHE=/tmp/go-mod-cache go run .
```

## Проверки
```bash
curl -s http://localhost:8093/stats/course
curl -s http://localhost:8093/stats/top-teachers
curl -s http://localhost:8093/stats/raw-vs-query
```
